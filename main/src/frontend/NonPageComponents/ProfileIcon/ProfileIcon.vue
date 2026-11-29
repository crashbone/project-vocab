<template>
    <!-- Top bar profile icon (user's initial); opens the profile menu. Styled by .top-bar .right .profile-icon (Page.scss). -->
    <div v-if="user" class="pointer profile-icon" @click="openProfileMenu">{{ user.initial }}</div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useAppStore } from '@/stores/appStore'
import { openProfileMenu } from '@/junk/profileMenu'

const appStore = useAppStore()
const user = computed(() => appStore.initialData?.user)
</script>
