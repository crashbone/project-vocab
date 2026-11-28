<template>
    <!-- mousedown is prevented so an open card does not blur (and shift this button) before the click. -->
    <div class="paste-button pointer" @mousedown.prevent @click="onClick">Paste</div>
</template>

<script setup lang="ts">
import { showConfirmationPopup, closeConfirmationPopup } from '@/NonPageComponents/ConfirmationPopup/confirmationPopup'

// The clipboard text, with '\n' line endings.
const emit = defineEmits<{ text: [value: string] }>()

const onClick = async () => {
    let text: string
    try {
        text = await navigator.clipboard.readText()
    } catch {
        showConfirmationPopup({
            title: 'Could not read the clipboard.',
            buttons: [{ name: 'OK', click: closeConfirmationPopup }],
        })
        return
    }
    if (text.trim() !== '') emit('text', text.replace(/\r\n?/g, '\n'))
}
</script>

<style lang="scss">
.paste-button {
  align-self: center;
  padding: 8px 28px;
  border: 1px solid rgba($color-lilac-700, 0.5);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.6);
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.15);
  color: $color-lilac-800;
  font-size: $font-size-small;
  font-weight: 700;
}
</style>
