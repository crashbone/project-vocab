import psycopg2, os, sys, subprocess
from fastapi import APIRouter, Cookie, HTTPException, Depends
from pydantic import BaseModel
from psycopg2.extras import RealDictCursor
from backend.jwt_handler import verify_app_jwt
from backend.roles import USERS_ROLES, Role
from backend.db_util.get_user_by_id import get_user_by_id
from backend.os import detect_os, OS
from shared import deploy

POSTGRES_HOST = os.getenv("POSTGRES_HOST")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")

router = APIRouter()

class DeployRequestData(BaseModel):
    migrations: list[str]

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        dbname=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        cursor_factory=RealDictCursor,
    )

def auth_required(access_token: str = Cookie(None)):
    if not access_token:
        raise HTTPException(401, "Missing access token cookie")
    try:
        return verify_app_jwt(access_token)
    except Exception:
        raise HTTPException(401, "Invalid or expired token")

def admin_required(token_data=Depends(auth_required)):
    if not token_data or 'userid' not in token_data:
        raise HTTPException(status_code=401, detail="Invalid token data")

    full_user = get_user_by_id(token_data['userid'])
    if not full_user:
        raise HTTPException(status_code=404, detail="User not found")

    if Role.ADMIN not in USERS_ROLES.get(full_user.get("email"), []):
        raise HTTPException(status_code=403, detail="Admin privileges required")

    return full_user

def start_deploy_script(migrations: list[str]):
    # Detached: the script outlives this server, which it restarts.
    popen_kwargs = {
        "close_fds": True,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if detect_os() == OS.Windows:
        popen_kwargs["creationflags"] = 0x00000008  # DETACHED_PROCESS
    else:
        popen_kwargs["start_new_session"] = True

    subprocess.Popen(
        [sys.executable, str(deploy.SCRIPT_PATH), "--migrations", *migrations],
        **popen_kwargs
    )

@router.post("/admin/deploy")
def deploy_handler(deployRequestData: DeployRequestData, user=Depends(admin_required)):
    try:
        conn = get_db_connection()
        try:
            listed = deploy.list_migrations(conn)
        finally:
            conn.close()

        # Only listed, pending names ever reach the command line.
        pending = {migration["name"] for migration in listed if migration["applied_at"] is None}
        invalid = [name for name in deployRequestData.migrations if name not in pending]
        if invalid:
            raise HTTPException(400, f"Not a pending migration: {', '.join(invalid)}")

        start_deploy_script(deployRequestData.migrations)

        return {"status": "success"}

    except HTTPException as he:
        raise he
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))
