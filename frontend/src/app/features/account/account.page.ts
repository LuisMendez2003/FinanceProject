import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api } from '../../core/api';
import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/util';

@Component({
  selector: 'app-account-page',
  imports: [FormsModule],
  templateUrl: './account.page.html',
})
export class AccountPage {
  private readonly api = inject(Api);
  private readonly auth = inject(AuthService);

  readonly email = signal<string | null>(null);
  readonly message = signal<string | null>(null);
  readonly error = signal<string | null>(null);

  current = '';
  next = '';
  repeat = '';

  constructor() {
    this.api.me().then((m) => this.email.set(m.email)).catch(() => undefined);
  }

  async changePassword(): Promise<void> {
    this.message.set(null);
    this.error.set(null);
    if (this.next.length < 10) {
      this.error.set('La nueva contraseña debe tener al menos 10 caracteres');
      return;
    }
    if (this.next !== this.repeat) {
      this.error.set('Las contraseñas nuevas no coinciden');
      return;
    }
    try {
      const res = await this.api.changePassword({
        current_password: this.current,
        new_password: this.next,
      });
      this.auth.setToken(res.access_token);
      this.current = this.next = this.repeat = '';
      this.message.set('Contraseña actualizada. Se cerró tu sesión en los demás dispositivos.');
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async logoutEverywhere(): Promise<void> {
    if (!confirm('¿Cerrar tu sesión en todos los dispositivos, incluido este?')) return;
    try {
      await this.api.logoutAll();
      this.auth.logout();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }
}