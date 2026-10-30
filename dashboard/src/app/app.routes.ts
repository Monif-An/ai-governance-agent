import { Routes } from '@angular/router';
import { OversightPageComponent } from './oversight/oversight-page/oversight-page.component';
import { AuditTrailComponent } from './audit/audit-trail/audit-trail.component';

export const routes: Routes = [
  { path: '', redirectTo: 'queue', pathMatch: 'full' },
  { path: 'queue', component: OversightPageComponent },
  { path: 'audit', component: AuditTrailComponent },
  { path: '**', redirectTo: 'queue' },
];
