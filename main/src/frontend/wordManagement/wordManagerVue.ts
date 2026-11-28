import { PageModel } from "@/wordManagement/PageModel"
import { fetchPages } from "@/wordManagement/fetchPages"
import { fetchPracticeSessions } from "@/wordManagement/fetchPracticeSessions"
import { toPracticeSession } from "@/junk/util/practiceStats"
import { WordManager } from "@/wordManagement/wordManager"
import { DashboardModel } from "@/wordManagement/DashboardModel"
import { PageType } from "@/wordManagement/PageType"

// TODO: DO STH BETTER (pagemodel and wordmodel should not be created and set up like this, this is shit code)
export const fetchPagesBuildDashboardModel = async (): Promise<DashboardModel> => {
  try {
    const [pagesJsons, sessionJsons] = await Promise.all([fetchPages(), fetchPracticeSessions()])
    const pageModels: PageModel[] = []

    pagesJsons.forEach(pageJson => {
      const wordManager = WordManager.instance;

      if (pageJson.type === PageType.MULTIPLE_CHOICE) {
        pageModels.push(new PageModel(pageJson, [], wordManager.setupMultipleChoice(pageJson.words)))
        return
      }

      const wordsWordManager = wordManager.setupWords(pageJson.words)
      pageModels.push(new PageModel(pageJson, wordsWordManager))
    })

    const dashboardModel = new DashboardModel(pageModels, sessionJsons.map(toPracticeSession))

    // Return result so caller can await it
    return dashboardModel
  } catch (err) {
    console.error('Failed to fetch and setup pages', err)
    throw err // propagate error to caller
  }
}