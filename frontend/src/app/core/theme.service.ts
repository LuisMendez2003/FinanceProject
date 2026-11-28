import { Injectable, signal } from '@angular/core';

const KEY = 'finance.theme';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  readonly dark = signal(ThemeService.initial());

  constructor() {
    this.apply();
  }

  toggle(): void {
    this.dark.update((v) => !v);
    this.apply();
  }

  private apply(): void {
    const isDark = this.dark();

    document.documentElement.classList.toggle('dark-theme', isDark);
    document.documentElement.style.colorScheme = isDark ? 'dark' : 'light';

    localStorage.setItem(KEY, isDark ? 'dark' : 'light');
  }

  private static initial(): boolean {
    const saved = localStorage.getItem(KEY);
    return saved
      ? saved === 'dark'
      : matchMedia('(prefers-color-scheme: dark)').matches;
  }
}