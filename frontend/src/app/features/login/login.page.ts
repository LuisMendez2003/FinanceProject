import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-login-page',
  imports: [ReactiveFormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule, MatIconModule],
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
  readonly canRegister = signal(false);

  constructor() {
    this.auth.registrationEnabled().then((enabled) => this.canRegister.set(enabled));
  }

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
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 401
          ? 'Correo o contraseña incorrectos'
          : e instanceof HttpErrorResponse && e.status === 429
            ? String(e.error?.detail ?? 'Demasiados intentos')
            : 'No se pudo conectar con el servidor',
      );
    } finally {
      this.loading.set(false);
    }
  }
}