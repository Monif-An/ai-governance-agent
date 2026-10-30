import { Routes } from '@angular/router';
import { OversightPageComponent } from './oversight/oversight-page/oversight-page.component';
import { AuditLogComponent } from './audit/audit-log/audit-log.component';

export const routes: Routes = [
  { path: '', redirectTo: 'queue', pathMatch: 'full' },
  { path: 'queue', component: OversightPageComponent },
  { path: 'audit', component: AuditLogComponent },
  { path: '**', redirectTo: 'queue' },
];
