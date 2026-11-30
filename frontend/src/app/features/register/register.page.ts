import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { AbstractControl, FormBuilder, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';

export const MIN_PASSWORD = 10;

function passwordsMatch(group: AbstractControl): ValidationErrors | null {
  const { password, confirm } = group.value as { password: string; confirm: string };
  return password && confirm && password !== confirm ? { mismatch: true } : null;
}

@Component({
  selector: 'app-register-page',
  imports: [ReactiveFormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule, MatIconModule],
  templateUrl: './register.page.html',
  styleUrl: '../login/login.page.scss',
})
export class RegisterPage {
  private readonly fb = inject(FormBuilder);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);

  readonly minPassword = MIN_PASSWORD;
  readonly form = this.fb.nonNullable.group(
    {
      email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
      password: ['', [Validators.required, Validators.minLength(MIN_PASSWORD), Validators.maxLength(128)]],
      confirm: ['', Validators.required],
    },
    { validators: passwordsMatch },
  );
  readonly showPassword = signal(false);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  /** null mientras se consulta al backend. */
  readonly enabled = signal<boolean | null>(null);

  constructor() {
    this.auth.registrationEnabled().then((enabled) => this.enabled.set(enabled));
  }

  async submit(): Promise<void> {
    if (this.form.invalid || this.loading()) return;
    this.loading.set(true);
    this.error.set(null);
    const { email, password } = this.form.getRawValue();
    try {
      await this.auth.register(email.trim(), password);
      await this.auth.login(email.trim(), password, true);
      await this.router.navigateByUrl('/');
    } catch (e) {
      this.error.set(registerError(e));
    } finally {
      this.loading.set(false);
    }
  }
}

export function registerError(e: unknown): string {
  if (!(e instanceof HttpErrorResponse)) return 'Ocurrió un error inesperado';
  switch (e.status) {
    case 409:
      return 'Ese correo ya tiene una cuenta. Inicia sesión.';
    case 403:
      return 'El registro está deshabilitado.';
    case 422:
      return `Revisa el correo y que la contraseña tenga al menos ${MIN_PASSWORD} caracteres.`;
    case 429:
      return String(e.error?.detail ?? 'Demasiados intentos. Intenta más tarde.');
    case 0:
      return 'No se pudo conectar con el servidor';
    default:
      return 'Ocurrió un error inesperado';
  }
}
