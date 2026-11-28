<template>
    <Teleport to="body">
        <div v-if="state.visible" class="deploy-popup-overlay" @click="close">
            <div class="deploy-popup" @click.stop>
                <div class="deploy-popup-close pointer" @click="close">
                    <SvgX url="/main/src/frontend/assets/svg/x.svg" :width="14" :height="14" />
                </div>
                <div class="deploy-popup-title">{{ state.status === 'started' ? 'Deploy started' : 'Deploy' }}</div>

                <template v-if="state.status !== 'started'">
                    <div v-if="state.status === 'loading'" class="deploy-popup-note">Loading...</div>
                    <template v-else-if="state.preview">
                        <div v-if="!state.preview.server" class="deploy-popup-note">
                            Only SQL runs on this machine (no code pull or restart).
                        </div>
                        <div v-if="!state.preview.migrations.length" class="deploy-popup-note">No SQL migrations.</div>
                        <div v-else class="deploy-popup-list">
                            <label v-for="migration in state.preview.migrations" :key="migration.name"
                                   class="deploy-popup-row"
                                   :class="migration.applied_at ? 'applied' : 'pointer'">
                                <input type="checkbox" v-model="state.selected" :value="migration.name"
                                       :disabled="!!migration.applied_at || state.status === 'sending'" />
                                <div class="deploy-popup-migration">
                                    <div>{{ migration.name }}</div>
                                    <div class="deploy-popup-date">
                                        {{ migration.changed_at ?? 'not committed' }}
                                        <span v-if="migration.applied_at" class="deploy-popup-badge">applied</span>
                                    </div>
                                </div>
                            </label>
                        </div>
                    </template>
                    <div v-if="state.error" class="deploy-popup-error">{{ state.error }}</div>
                </template>

                <div class="deploy-popup-buttons">
                    <button v-if="state.status === 'started'" type="button" class="deploy-popup-btn pointer"
                            @click="close">
                        OK
                    </button>
                    <template v-else>
                        <button type="button" class="deploy-popup-btn pointer" @click="close">Cancel</button>
                        <button type="button" class="deploy-popup-btn pointer" :disabled="!canDeploy"
                                @click="startDeploy">
                            Deploy
                        </button>
                    </template>
                </div>
            </div>
        </div>
    </Teleport>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { deployPopupState, closeDeployPopup, startDeploy } from './deployPopup'

const state = deployPopupState
const close = closeDeployPopup

// On the server a deploy without SQL still updates the code; elsewhere there must be pending SQL.
const canDeploy = computed(() =>
    state.status === 'ready'
    && !!state.preview
    && (state.preview.server || state.preview.migrations.some((m) => !m.applied_at)),
)
</script>

<style lang="scss">
.deploy-popup-overlay {
    position: fixed;
    inset: 0;
    z-index: 2000;
    background: rgba(0, 0, 0, 0.25);
    display: flex;
    justify-content: center;
    align-items: center;
}

.deploy-popup {
    position: relative;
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

    .deploy-popup-close {
        position: absolute;
        top: 10px;
        right: 12px;
        padding: 4px;
        opacity: 0.5;

        &:hover {
            opacity: 1;
        }
    }

    .deploy-popup-title {
        font-size: $font-size-title;
        font-weight: 700;
        margin-bottom: 18px;
    }

    .deploy-popup-note,
    .deploy-popup-error {
        font-size: $font-size-small;
        margin-bottom: 14px;
        overflow-wrap: anywhere;
    }

    .deploy-popup-error {
        color: $color-error;
        max-height: 20dvh;
        overflow-y: auto;
    }

    .deploy-popup-list {
        max-height: 40dvh;
        overflow-y: auto;
        margin-bottom: 18px;
        text-align: left;
        font-size: $font-size-small;

        .deploy-popup-row {
            display: flex;
            align-items: flex-start;
            gap: 10px;
            padding: 8px 0;

            &.applied {
                opacity: 0.5;
            }

            input {
                margin-top: 2px;
                accent-color: $color-lilac-700;
            }

            // Shrink is restored explicitly because of the global `* { flex-shrink: 0 }`.
            .deploy-popup-migration {
                flex: 1 1 0;
                min-width: 0;
                overflow-wrap: anywhere;
                font-weight: 700;

                .deploy-popup-date {
                    font-weight: 400;
                    opacity: 0.7;
                }

                .deploy-popup-badge {
                    display: inline-block;
                    margin-left: 6px;
                    padding: 0 6px;
                    border-radius: 6px;
                    border: 1px solid rgba($color-lilac-700, 0.5);
                    font-weight: 700;
                }
            }
        }
    }

    .deploy-popup-buttons {
        display: flex;
        gap: 12px;
        justify-content: center;

        .deploy-popup-btn {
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
