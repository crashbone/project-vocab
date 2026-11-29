import { getDateTitle } from "@/junk/util/getDateTitle"
import type { PageModel } from "./PageModel"
import { rankFrequentPages, type PracticeSession } from "@/junk/util/practiceStats"

// Re-defining the types based on the refactoring request
type PageModelIdsGrouped = {
  frequent: number[], // Array of PageModel IDs
  recent: number[],   // Array of PageModel IDs
}

const AMOUNT_OF_RECENT_PAGES = 2
const AMOUNT_OF_FREQUENT_PAGES = 3

export class DashboardModel {
  AMOUNT_OF_RECENT_PAGES = AMOUNT_OF_RECENT_PAGES
  AMOUNT_OF_FREQUENT_PAGES = AMOUNT_OF_FREQUENT_PAGES
  practiceSessions: PracticeSession[]
  
  // Stores the sorted arrays of PageModel IDs
  pageModelIdsGrouped: PageModelIdsGrouped
  
  // Stores the actual PageModel objects, keyed by ID (using the imported PageModel type)
  pageModelMap: Record<number, PageModel>;
  
  restTitle: string

  constructor(pageModels: PageModel[], practiceSessions: PracticeSession[] = []) { // Uses imported PageModel[]
    this.practiceSessions = practiceSessions
    this.pageModelMap = pageModels.reduce((map, page) => {
      map[page.id] = page
      return map
    }, {} as Record<number, PageModel>)
    this.pageModelIdsGrouped = this.buildPageModels()
    this.restTitle = this.getRestTitle()
  }


  // Re-sorts the groups after a page's practice statistics changed.
  regroup() {
    this.pageModelIdsGrouped = this.buildPageModels()
    this.restTitle = this.getRestTitle()
  }

  setPracticeSessions(sessions: PracticeSession[]) {
    this.practiceSessions = sessions
    this.regroup()
  }

  // Adds a running session or replaces its earlier state.
  upsertPracticeSession(session: PracticeSession) {
    this.setPracticeSessions([...this.practiceSessions.filter(s => s.id !== session.id), session])
  }

  private buildPageModels(): PageModelIdsGrouped {
    const allIds = Object.keys(this.pageModelMap).map(Number)
    const lastEnds = new Map<number, number>()
    this.practiceSessions.forEach(s => lastEnds.set(s.pageId, Math.max(s.endedAt, lastEnds.get(s.pageId) ?? 0)))
    Object.values(this.pageModelMap).forEach(page => page.lastEntryAt = lastEnds.get(page.id) ?? page.createdAt)
    // Only practiced pages; sessions of pages deleted meanwhile are skipped.
    const frequentIds = rankFrequentPages(this.practiceSessions).filter(id => this.pageModelMap[id])
    const recentIds = [...allIds]
    recentIds.sort((aId, bId) => 
      this.pageModelMap[bId].lastEntryAt - this.pageModelMap[aId].lastEntryAt
    )
    return {
      frequent: frequentIds,
      recent: recentIds
    }
  }


  private getRestTitle(): string {
    if (this.pageModelIdsGrouped.recent.length <= AMOUNT_OF_RECENT_PAGES) {
      return "";
    }
    
    
    const pageId = this.pageModelIdsGrouped.recent[AMOUNT_OF_RECENT_PAGES]
    const lastEntryPage = this.pageModelMap[pageId]
    
    if (!lastEntryPage) {
        // This should not happen if buildPageModels worked correctly
        return ""; 
    }

    return getDateTitle(new Date(lastEntryPage.lastEntryAt))
  }


}