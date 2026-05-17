import { Routes } from '@angular/router';
import { GovernanceDashboardComponent } from './governance-dashboard/governance-dashboard.component';
import { EducationDashboardComponent } from './education/education-dashboard/education-dashboard.component';
import { AuditLogComponent } from './audit/audit-log/audit-log.component';

export const routes: Routes = [
  { path: '', redirectTo: 'dashboard', pathMatch: 'full' },
  { path: 'dashboard', component: GovernanceDashboardComponent },
  { path: 'education', component: EducationDashboardComponent },
  { path: 'audit', component: AuditLogComponent }
];
