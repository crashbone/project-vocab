<template>
    <Teleport to="body">
        <!-- The unlock popup can only be left through Logout. -->
        <div v-if="state.visible" class="encryption-popup-overlay" @click="dismiss">
            <form class="encryption-popup" @click.stop @submit.prevent="submit">
                <div class="encryption-popup-title">{{ TITLES[state.mode] }}</div>
                <div v-if="state.mode === 'enable'" class="encryption-popup-note">
                    The password you enter is never sent. Your device locks your data with this password and the
                    server keeps it locked.
                    <div class="encryption-popup-warning">
                        If you forget your password, your data can never be unlocked and you will lose it.
                    </div>
                </div>
                <input v-model="state.password" class="encryption-popup-input" type="password" placeholder="Password"
                       :autocomplete="state.mode === 'enable' ? 'new-password' : 'current-password'"
                       :disabled="state.working" />
                <input v-if="state.mode === 'enable'" v-model="state.repeatedPassword" class="encryption-popup-input"
                       type="password" placeholder="Repeat password" autocomplete="new-password"
                       :disabled="state.working" />
                <div v-if="state.working" class="encryption-popup-note">Working, this takes a moment...</div>
                <div v-else-if="state.error" class="encryption-popup-note encryption-popup-error">{{ state.error }}</div>

                <div class="encryption-popup-buttons">
                    <button v-if="state.mode === 'unlock'" type="button" class="encryption-popup-btn pointer"
                            :disabled="state.working" @click="onLogout">
                        Logout
                    </button>
                    <button v-else type="button" class="encryption-popup-btn pointer" :disabled="state.working"
                            @click="close">
                        Cancel
                    </button>
                    <button type="submit" class="encryption-popup-btn pointer"
                            :disabled="state.working || !state.password">
                        {{ BUTTONS[state.mode] }}
                    </button>
                </div>
            </form>
        </div>
    </Teleport>
</template>

<script setup lang="ts">
import { logout } from '@/junk/session'
import { encryptionPopupState, closeEncryptionPopup, submitEncryptionPopup } from './encryptionPopup'

const TITLES = { enable: 'Encrypt my data', disable: 'Turn off encryption', unlock: 'Enter your password' }
const BUTTONS = { enable: 'Encrypt', disable: 'Turn off', unlock: 'Unlock' }

const state = encryptionPopupState
const close = closeEncryptionPopup
const submit = submitEncryptionPopup

const dismiss = () => {
    if (state.mode !== 'unlock' && !state.working) close()
}

const onLogout = async () => {
    if (await logout()) close()
}
</script>

<style lang="scss">
.encryption-popup-overlay {
    position: fixed;
    inset: 0;
    z-index: 2000;
    background: rgba(0, 0, 0, 0.25);
    display: flex;
    justify-content: center;
    align-items: center;
}

.encryption-popup {
    background: linear-gradient(60deg, $color-pastel-pink-100, white 40%);
    border: 1px solid rgba(0, 0, 0, 0.3);
    color: $color-lilac-800;
    border-radius: 18px;
    box-shadow: 0 8px 30px rgba(0, 0, 0, 0.2);
    padding: 24px 28px;
    width: min(420px, calc(100vw - 32px));
    max-height: calc(100dvh - 32px);
    overflow-y: auto;
    text-align: center;
    // Keyframes come from ConfirmationPopup.vue.
    animation: confirmationPopupIn 0.15s ease-out;

    .encryption-popup-title {
        font-size: $font-size-title;
        font-weight: 700;
        margin-bottom: 18px;
    }

    .encryption-popup-note {
        font-size: $font-size-small;
        margin-bottom: 14px;
    }

    .encryption-popup-error {
        color: $color-error;
    }

    .encryption-popup-warning {
        margin-top: 10px;
        font-weight: 700;
        color: $color-error;
    }

    .encryption-popup-input {
        display: block;
        width: 100%;
        margin-bottom: 14px;
        padding: 10px 14px;
        border-radius: 12px;
        border: 1px solid rgba($color-lilac-700, 0.3);
        background: white;
        font-family: inherit;
        // 16px: iOS zooms into smaller inputs.
        font-size: $font-size-title;
        color: inherit;
    }

    .encryption-popup-buttons {
        display: flex;
        gap: 12px;
        justify-content: center;

        .encryption-popup-btn {
            padding: 10px 22px;
            border-radius: 12px;
            font-family: inherit;
            font-weight: 700;
            font-size: $font-size-small;
            color: inherit;
            background: rgba($color-lilac-700, 0.1);
            border: 1px solid rgba($color-lilac-700, 0.3);

            &:hover:enabled {
                background: rgba($color-lilac-700, 0.2);
            }

            &:disabled {
                opacity: 0.4;
                cursor: default;
            }
        }
    }
}
</style>
