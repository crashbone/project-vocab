import type { PageJSON } from "@/wordManagement/fetchPages";
import { WordMode } from "./WordMode";
import type { WordModel } from "./WordModel";
import { PageType } from "./PageType";
import type { MultipleChoiceQuestion } from "./wordManager";

export class PageModel {
  id: number;
  name: string
  description: string
  wordModels: WordModel[]
  modeWords: WordMode
  createdAt: number
  // Latest practice session, otherwise createdAt (set by DashboardModel).
  lastEntryAt: number
  type: PageType
  // Filled only on MULTIPLE_CHOICE pages; wordModels is empty then.
  questions: MultipleChoiceQuestion[]

  constructor(pageJson: PageJSON, wordModels: WordModel[], questions: MultipleChoiceQuestion[] = []) {
    this.id = pageJson.id;
    this.name = pageJson.name;
    this.description = pageJson.description;
    this.wordModels = wordModels;
    this.modeWords = WordMode.SHORT;
    this.createdAt = new Date(pageJson.created_at).getTime()
    this.lastEntryAt = this.createdAt
    this.type = pageJson.type ?? PageType.PAGE
    this.questions = questions
  }

  get words() {
    if (this.type === PageType.MULTIPLE_CHOICE) {
      return this.questions.map(q => q.question)
    }
    return this.wordModels.map(word => word.word)
  }

  toggleAll() {
    const nextMode = ((this.modeWords + 1) % Object.keys(WordMode).length) as WordMode;
    this.wordModels.forEach((wordModel) => {
        wordModel.switchMode(nextMode);
    });
  }
}