import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { AuthService } from '../../core/auth.service';
import { LoginPage } from './login.page';

function setup(enabled: boolean) {
  const auth = {
    registrationEnabled: vi.fn().mockResolvedValue(enabled),
    rememberedEmail: signal<string | null>(null),
    login: vi.fn().mockResolvedValue(undefined),
  };
  TestBed.configureTestingModule({
    imports: [LoginPage],
    providers: [provideRouter([]), { provide: AuthService, useValue: auth }],
  });
  return TestBed.createComponent(LoginPage);
}

async function render(enabled: boolean): Promise<HTMLElement> {
  const fixture = setup(enabled);
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('LoginPage', () => {
  it('muestra el botón de registro cuando está habilitado', async () => {
    const button = (await render(true)).querySelector<HTMLAnchorElement>('a.register');
    expect(button?.textContent?.trim()).toBe('Crear cuenta');
    expect(button?.getAttribute('href')).toBe('/register');
  });

  it('oculta el botón de registro cuando está cerrado', async () => {
    expect((await render(false)).querySelector('a.register')).toBeNull();
  });
});
