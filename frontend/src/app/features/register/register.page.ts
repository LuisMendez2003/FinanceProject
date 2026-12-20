import { Component, OnInit, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { GoogleButtonComponent } from '../../shared/google-button/google-button.component';

@Component({
  selector: 'app-register-page',
  imports: [RouterLink, MatButtonModule, GoogleButtonComponent],
  templateUrl: './register.page.html',
  styleUrl: './register.page.scss',
})
export class RegisterPage implements OnInit {
  private readonly auth = inject(AuthService);

  // null mientras consulta al backend; true/false cuando ya responde.
  readonly enabled = signal<boolean | null>(null);

  async ngOnInit(): Promise<void> {
    this.enabled.set(await this.auth.registrationEnabled());
  }
}