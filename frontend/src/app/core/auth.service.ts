import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { API_URL } from './api.config';

const TOKEN_KEY = 'finance.token';
const EMAIL_KEY = 'finance.email';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  private readonly _token = signal<string | null>(localStorage.getItem(TOKEN_KEY));
  readonly token = this._token.asReadonly();
  readonly isLoggedIn = computed(() => this._token() !== null);

  private readonly _rememberedEmail = signal<string | null>(localStorage.getItem(EMAIL_KEY));
  readonly rememberedEmail = this._rememberedEmail.asReadonly();

  async login(email: string, password: string, remember = true): Promise<void> {
    const body = new URLSearchParams({ username: email, password });
    const res = await firstValueFrom(
      this.http.post<{ access_token: string }>(`${API_URL}/auth/login`, body.toString(), {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      }),
    );
    localStorage.setItem(TOKEN_KEY, res.access_token);
    this._token.set(res.access_token);
    if (remember) {
      localStorage.setItem(EMAIL_KEY, email);
      this._rememberedEmail.set(email);
    } else {
      this.forgetUser();
    }
  }

  logout(): void {
    localStorage.removeItem(TOKEN_KEY);
    this._token.set(null);
    this.router.navigateByUrl('/login');
  }

  forgetUser(): void {
    localStorage.removeItem(EMAIL_KEY);
    this._rememberedEmail.set(null);
  }

  setToken(token: string): void {
    localStorage.setItem(TOKEN_KEY, token);
    this._token.set(token);
  }  
}