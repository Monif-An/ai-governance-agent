import { Component, Input } from '@angular/core';
import { Explanation } from '../../models/explanation.model';

@Component({
  selector: 'app-health-explanation-panel',
  standalone: true,
  templateUrl: './health-explanation-panel.component.html',
  styleUrls: ['./health-explanation-panel.component.css']
})
export class HealthExplanationPanelComponent {
  @Input() explanation!: Explanation;
}
