import { DatePipe, JsonPipe, KeyValuePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, effect, inject, signal } from '@angular/core';

import { API_BASE_URL } from '../../api.config';
import { Explanation } from '../../models/case.model';
import { apiErrorText } from '../../services/api-error';
import { CaseService } from '../../services/case.service';
import { ReviewerService } from '../../services/reviewer.service';
import {
  agreementLine,
  caseRef,
  chipClass,
  confidenceText,
  contextLines,
  contextNoteText,
  coverageText,
  declaredControlText,
  isPlaceholderTarget,
  reasonText,
  stateText,
  uncertainIntentText,
  verdictMeaning,
  verdictText,
} from '../case-display';
import { ReviewFormComponent } from '../review-form/review-form.component';

interface ExplanationState {
  caseId: number;
  explanation: Explanation | null;
  error: string | null;
}

/** The explainability panel for the selected case: what the agent decided, why, and the review. */
@Component({
  selector: 'app-case-panel',
  standalone: true,
  imports: [DatePipe, JsonPipe, KeyValuePipe, ReviewFormComponent],
  templateUrl: './case-panel.component.html',
  styleUrls: ['./case-panel.component.css'],
})
export class CasePanelComponent {
  readonly service = inject(CaseService);
  readonly reviewers = inject(ReviewerService);
  private readonly baseUrl = inject(API_BASE_URL);

  private readonly state = signal<ExplanationState | null>(null);

  readonly selected = this.service.selected;
  /** The explanation of the selected case, once it has arrived (never another case's). */
  readonly explanation = computed(() => {
    const s = this.state();
    return s && s.caseId === this.selected()?.id ? s : null;
  });
  readonly moreCited = computed(() => {
    const e = this.explanation()?.explanation;
    return e ? Math.max(e.total_cited - e.citations.length, 0) : 0;
  });
  readonly reviewerName = computed(() => {
    const id = this.selected()?.review?.reviewer_id;
    const known = this.reviewers.reviewers().find((r) => r.id === id);
    return known ? `${known.name} (${known.role.replace(/_/g, ' ')})` : (id ?? '');
  });

  readonly agreementLine = agreementLine;
  readonly caseRef = caseRef;
  readonly chipClass = chipClass;
  readonly confidenceText = confidenceText;
  readonly contextLines = contextLines;
  readonly contextNoteText = contextNoteText;
  readonly declaredControlText = declaredControlText;
  readonly coverageText = coverageText;
  readonly isPlaceholderTarget = isPlaceholderTarget;
  readonly uncertainIntentText = uncertainIntentText;
  readonly reasonText = reasonText;
  readonly stateText = stateText;
  readonly verdictMeaning = verdictMeaning;
  readonly verdictText = verdictText;

  constructor() {
    this.reviewers.load();
    // Only the id and whether the case exists matter: a reload of the lists must not refetch.
    const present = computed(() => this.selected() !== null);
    effect((onCleanup) => {
      const id = this.service.selectedId();
      if (id === null || !present()) return;
      const subscription = this.service.explanation(id).subscribe({
        next: (explanation) => this.state.set({ caseId: id, explanation, error: null }),
        error: (err: HttpErrorResponse) =>
          this.state.set({ caseId: id, explanation: null, error: apiErrorText(err, this.baseUrl) }),
      });
      onCleanup(() => subscription.unsubscribe());
    });
  }
}
