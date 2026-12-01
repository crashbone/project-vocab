<template>
    <div class="app-frame page dashboard">
        <!-- TOP BAR -->
        <div class="top-bar">
            <div class="top-bar-inner-container">
                <div class="left pointer"></div>
                <div v-if="!searchOpen" class="middle header1">
                    PROJECT VOCAB
                </div>
                <div v-else class="middle">
                    <input ref="search-input" v-model="searchQuery" class="search-input" type="text"
                           placeholder="Search pages and words" @keydown.esc="closeSearch" />
                </div>
                <div class="right">
                    <SvgX v-if="!searchOpen" class="pointer" url="/main/src/frontend/assets/svg/search.svg" :width="27" :height="27"
                          @click="openSearch" />
                    <SvgX v-else class="pointer" url="/main/src/frontend/assets/svg/x.svg" :width="18" :height="18"
                          style="align-self: center;" @click="closeSearch" />
                    <ProfileIcon />
                </div>
            </div>

        </div>

        <!-- CONTENT -->
        <div ref="content" class="page-content-container-1" @scroll="saveScroll">
            <div class="welcome-message">
                <div class="welcome-left">
                    <div class="welcome-img"></div>
                </div>
                <div class="welcome-right">
                    <div class="welcome-right-inner-container">
                        <div class="welcome-subtitle">Hey, welcome back!</div>
                        <div class="welcome-text">{{ welcomeText }}</div>
                    </div>

                </div>
            </div>
            <template v-if="model">
                <div class="section"
                     v-for="section in sections"
                     :key="section.title">
                    <div class="sub-title header1">{{ section.title }}</div>
                    <div v-if="searchQuery.trim() && section.ids.length === 0" class="no-results">No results</div>
                    <div class="word-page-buttons-container">
                        <template v-for="(pageModel, index) in section.ids.map((pageModelId: number) => model!.pageModelMap[pageModelId])"
                                  :key="index">
                            <ButtonX @tap="pageClick(pageModel.id)"
                                     :index="section.offset + index"
                                     v-context-menu="[
                                        { name: 'Delete', click: () => onDeleteClick(pageModel.id) },
                                    ]">
                                <div class="card-row">
                                    <div class="top-left">{{ pageModel.name }}</div>
                                    <div class="top-right">{{ pageModel.words.length }} {{ pageModel.type === PageType.MULTIPLE_CHOICE ? 'Questions' : 'Words' }}</div>
                                </div>
                                <div class="card-row">
                                    <div class="bottom-left"> {{ pageModel.words.slice(0, 3).join(', ') }}</div>
                                    <div class="bottom-right">{{ formatShortDate(new Date(pageModel.createdAt)) }}</div>
                                </div>
                            </ButtonX>
                        </template>
                    </div>
                </div>
            </template>
            <div @click="onAddClick" class="add-page-button">+</div>

        </div>

    </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, useTemplateRef, watch } from "vue";
import { useRouter } from 'vue-router'
import { useAppStore } from '@/stores/appStore'
import { formatShortDate } from '@/junk/util/formatShortDate';
import { CREATED_GROUPS, getCreatedGroup } from '@/junk/util/getCreatedGroup';
import { getPracticeGapText } from '@/junk/util/getPracticeGapText';
import { lastPracticeDay } from '@/junk/util/practiceStats';
import { sendDeletePageRequest } from '@/wordManagement/deletePageRequest';
import { showContextMenu } from '@/NonPageComponents/ContextMenu/contextMenu'
import { PageType } from '@/wordManagement/PageType';
import type { PageModel } from '@/wordManagement/PageModel';
import { loadPageState, savePageState, PAGE_STATE_KEYS } from '@/junk/pageStateService';
import type { AddPageDraft } from '@/Pages/PageAddPage/addPageDraft';

const appStore = useAppStore()

const model = computed(() => appStore.dashboardModel)

// Greeting line: the last practice day and the time practiced on it.
// Without any session yet: based on the date of the most recently practiced page.
const welcomeText = computed(() => {
    const dashboard = model.value
    const lastDay = dashboard ? lastPracticeDay(dashboard.practiceSessions) : undefined
    if (lastDay) return getPracticeGapText(new Date(lastDay.endedAt), lastDay.seconds)
    const lastEntryAt = dashboard
        ? Math.max(0, ...Object.values(dashboard.pageModelMap ?? {}).map(p => p.lastEntryAt))
        : 0
    return getPracticeGapText(lastEntryAt > 0 ? new Date(lastEntryAt) : undefined)
})

/* ==============
 * === SEARCH ===
 * ============== */

const searchOpen = ref(false)
const searchQuery = ref('')
const searchInput = useTemplateRef<HTMLInputElement>('search-input')

const openSearch = () => {
    searchOpen.value = true
    nextTick().then(() => searchInput.value?.focus())
}

const closeSearch = () => {
    searchOpen.value = false
    searchQuery.value = ''
}

// Page name + content: both sides on word pages, question and answers on multiple choice.
const pageMatches = (page: PageModel, query: string) => {
    const texts = [
        page.name,
        ...page.wordModels.flatMap(w => [w.word, w.meaning]),
        ...page.questions.flatMap(q => [q.question, ...q.answers]),
    ]
    return texts.some(t => t?.toLowerCase().includes(query))
}

// While searching, a single results section replaces the groups (most recently practiced first).
const sections = computed(() => {
    const m = model.value
    if (!m) return []
    const query = searchQuery.value.trim().toLowerCase()
    if (query) {
        return [{
            title: 'RESULTS',
            offset: 0,
            ids: m.pageModelIdsGrouped.recent.filter(id => pageMatches(m.pageModelMap[id]!, query)),
        }]
    }
    const recent = m.pageModelIdsGrouped.recent.slice(0, m.AMOUNT_OF_RECENT_PAGES)
    const frequent = m.pageModelIdsGrouped.frequent.slice(0, m.AMOUNT_OF_FREQUENT_PAGES)
    // offset: running card number, so the card colors continue across the sections.
    const created = CREATED_GROUPS.map(group => ({
        title: group.toUpperCase(),
        ids: m.pageModelIdsGrouped.created.filter(id => getCreatedGroup(m.pageModelMap[id]!.createdAt) === group),
        offset: 0,
    }))
    let offset = recent.length + frequent.length
    created.forEach(section => {
        section.offset = offset
        offset += section.ids.length
    })
    return [
        { title: 'RECENT', ids: recent, offset: 0 },
        { title: 'FREQUENT', ids: frequent, offset: recent.length },
        ...created,
    ].filter(section => section.ids.length > 0)
})

/* ==============
 * === SCROLL ===
 * ============== */

// Returning to the dashboard continues where the list was left.
const content = useTemplateRef<HTMLElement>('content')
let scrollRestored = false

const saveScroll = () => {
    // Search results are a different list: their position is not saved.
    if (!scrollRestored || searchQuery.value.trim() || !content.value) return
    savePageState(PAGE_STATE_KEYS.dashboard, { scroll: content.value.scrollTop }, 'session')
}

// Only possible once the pages are rendered.
const restoreScroll = () => {
    if (scrollRestored || !model.value || !content.value) return
    scrollRestored = true
    content.value.scrollTop = loadPageState<{ scroll: number }>(PAGE_STATE_KEYS.dashboard, 'session')?.scroll ?? 0
}
onMounted(restoreScroll)
watch(model, () => nextTick(restoreScroll))


const router = useRouter()
const pageClick = (pageId: number) => {
    const isMultipleChoice = model.value?.pageModelMap[pageId]?.type === PageType.MULTIPLE_CHOICE
    router.push({ name: isMultipleChoice ? 'multiple_choice' : 'page', params: { pageId } })
}
const newPageClick = (type: PageType = PageType.PAGE) => {
    router.push({ name: 'add_page', query: type === PageType.PAGE ? {} : { type } })
}
// + always opens a menu: new page, new multiple choice, draft if any.
const onAddClick = (event: Event) => {
    const draft = loadPageState<AddPageDraft>(PAGE_STATE_KEYS.draft, 'local')
    const items = [
        { name: 'New Page', click: () => newPageClick(PageType.PAGE) },
        { name: 'New Multiple Choice', click: () => newPageClick(PageType.MULTIPLE_CHOICE) },
    ]
    if (draft) {
        items.push({
            name: `${draft.title} (Draft)`,
            click: () => router.push({ name: 'add_page', query: { draft: '1', ...(draft.type === PageType.PAGE ? {} : { type: draft.type }) } }),
        })
    }
    showContextMenu({ event, placement: 'top', align: 'end', items })
}

const onDeleteClick = (pageId: number) => {
    sendDeletePageRequest({ id: pageId }).then(async (res) => {
        if (res.success) {
            await appStore.loadPages()
        }
    })
}

</script>
<style src="./PageDashboard.scss" lang="scss"></style>