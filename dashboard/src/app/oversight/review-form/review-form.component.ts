import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnDestroy, computed, effect, inject, input, signal, untracked } from '@angular/core';

import { API_BASE_URL } from '../../api.config';
import { Case, ReviewVerdict } from '../../models/case.model';
import { reviewRefusalText } from '../../services/api-error';
import { CaseService } from '../../services/case.service';
import { ReviewerService } from '../../services/reviewer.service';
import { rolesText, verdictMeaning, verdictText } from '../case-display';

/**
 * The reviewer's verdict on a pending case. Every choice it offers comes from the API
 * (`allowed_verdicts`, `override`); the API alone decides whether a review is accepted.
 */
@Component({
  selector: 'app-review-form',
  standalone: true,
  templateUrl: './review-form.component.html',
  styleUrls: ['./review-form.component.css'],
})
export class ReviewFormComponent implements OnDestroy {
  readonly item = input.required<Case>({ alias: 'case' });

  private readonly service = inject(CaseService);
  readonly reviewers = inject(ReviewerService);
  private readonly baseUrl = inject(API_BASE_URL);

  readonly verdict = signal<ReviewVerdict | null>(null);
  readonly notes = signal('');
  readonly confirming = signal(false);
  readonly submitting = signal(false);
  readonly error = signal<string | null>(null);

  readonly label = computed(() => this.item().decision.status_label);
  readonly verdicts = computed(() => this.item().allowed_verdicts);
  readonly override = computed(() => this.item().override);
  /** Every role some fitting override rule names (the API checks the role again). */
  readonly overrideRoles = computed(() => [
    ...new Set((this.override()?.grounds ?? []).flatMap((g) => g.roles)),
  ]);
  /** Why the chosen reviewer cannot override, when the policy would let someone else. */
  readonly roleRefusal = computed(() => {
    const role = this.reviewers.current()?.role;
    const roles = this.overrideRoles();
    if (!this.override()?.permitted || !role || roles.includes(role)) return null;
    return `Only ${rolesText(roles)} may override this block (the chosen reviewer is ${rolesText([role])}).`;
  });
  readonly notesRequired = computed(() => {
    const v = this.verdict();
    return v !== null && this.item().notes_required_for.includes(v);
  });
  readonly canSubmit = computed(
    () =>
      this.reviewers.currentId() !== null &&
      this.verdict() !== null &&
      !this.isDisabled(this.verdict() as ReviewVerdict) &&
      !this.submitting() &&
      (!this.notesRequired() || this.notes().trim().length > 0),
  );

  readonly rolesText = rolesText;
  readonly verdictText = verdictText;
  readonly verdictMeaning = verdictMeaning;

  constructor() {
    // A chosen verdict, typed notes or a review on its way: automatic reloads wait.
    effect(() => {
      const inHand = this.verdict() !== null || this.notes().trim() !== '' || this.submitting();
      untracked(() => this.service.setEditing(inHand));
    });
    // A different case starts a fresh form; the reviewer stays chosen.
    const caseId = computed(() => this.item().id);
    effect(() => {
      caseId();
      untracked(() => {
        this.verdict.set(null);
        this.notes.set('');
        this.confirming.set(false);
        this.error.set(null);
      });
    });
  }

  ngOnDestroy(): void {
    this.service.setEditing(false);
  }

  /** An override the policy does not permit, or not for the chosen reviewer's role. */
  isDisabled(verdict: ReviewVerdict): boolean {
    return verdict === 'override' && (!this.override()?.permitted || this.roleRefusal() !== null);
  }

  choose(verdict: ReviewVerdict): void {
    if (this.isDisabled(verdict)) return;
    this.verdict.set(verdict);
    this.confirming.set(false);
    this.error.set(null);
  }

  submit(): void {
    if (!this.canSubmit()) return;
    if (this.verdict() === 'override' && !this.confirming()) {
      this.confirming.set(true);
      return;
    }
    this.send();
  }

  cancel(): void {
    this.confirming.set(false);
  }

  private send(): void {
    const reviewerId = this.reviewers.currentId();
    const verdict = this.verdict();
    if (reviewerId === null || verdict === null) return;
    this.submitting.set(true);
    this.error.set(null);
    this.service
      .review(this.item().id, { reviewer_id: reviewerId, verdict, notes: this.notes() })
      .subscribe({
        next: () => {
          this.submitting.set(false);
          this.confirming.set(false);
        },
        error: (err: HttpErrorResponse) => {
          this.submitting.set(false);
          this.confirming.set(false);
          this.error.set(reviewRefusalText(err, this.baseUrl));
        },
      });
  }
}
