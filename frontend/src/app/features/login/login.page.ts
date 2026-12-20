import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { GoogleButtonComponent } from '../../shared/google-button/google-button.component';

@Component({
  selector: 'app-login-page',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    GoogleButtonComponent,
  ],
  templateUrl: './login.page.html',
  styleUrl: './login.page.scss',
})
export class LoginPage {
  private readonly fb = inject(FormBuilder);
  private readonly router = inject(Router);
  readonly auth = inject(AuthService);

  readonly form = this.fb.nonNullable.group({
    email: [this.auth.rememberedEmail() ?? '', [Validators.required, Validators.email]],
    password: ['', Validators.required],
    remember: [true],
  });
  readonly showPassword = signal(false);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);

  initial(email: string): string {
    return email.charAt(0).toUpperCase();
  }

  notMe(): void {
    this.auth.forgetUser();
    this.form.controls.email.setValue('');
    this.form.controls.password.setValue('');
    this.error.set(null);
  }

  async submit(): Promise<void> {
    if (this.form.invalid || this.loading()) return;
    this.loading.set(true);
    this.error.set(null);
    try {
      const { email, password, remember } = this.form.getRawValue();
      await this.auth.login(email, password, remember);
      await this.router.navigateByUrl('/');
    } catch (e) {
      this.error.set(this.messageFor(e));
    } finally {
      this.loading.set(false);
    }
  }

  private messageFor(e: unknown): string {
    if (e instanceof HttpErrorResponse) {
      if (e.status === 401) return 'Correo o contraseña incorrectos';
      if (e.status === 429) return String(e.error?.detail ?? 'Demasiados intentos');
    }
    return 'No se pudo conectar con el servidor';
  }
}