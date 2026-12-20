import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { API_URL } from './api.config';

const TOKEN_KEY = 'finance.token';
const EMAIL_KEY = 'finance.email';

interface TokenResponse {
  access_token: string;
}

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
      this.http.post<TokenResponse>(`${API_URL}/auth/login`, body.toString(), {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      }),
    );
    this.setToken(res.access_token);
    if (remember) {
      localStorage.setItem(EMAIL_KEY, email);
      this._rememberedEmail.set(email);
    } else {
      this.forgetUser();
    }
  }

  async loginWithGoogle(credential: string): Promise<void> {
    const res = await firstValueFrom(
      this.http.post<TokenResponse>(`${API_URL}/auth/google`, { credential }),
    );
    this.setToken(res.access_token);
  }

  /** Si el backend tiene el registro abierto (ALLOW_REGISTRATION). Ante cualquier error, asume que no. */
  async registrationEnabled(): Promise<boolean> {
    try {
      const res = await firstValueFrom(
        this.http.get<{ enabled: boolean }>(`${API_URL}/auth/registration`),
      );
      return res.enabled === true;
    } catch {
      return false;
    }
  }

  setToken(token: string): void {
    localStorage.setItem(TOKEN_KEY, token);
    this._token.set(token);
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
}