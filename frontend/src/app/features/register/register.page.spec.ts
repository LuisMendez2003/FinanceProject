import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { vi } from 'vitest';
import { AuthService } from '../../core/auth.service';
import { RegisterPage, registerError } from './register.page';

function setup(enabled: boolean) {
  const auth = {
    registrationEnabled: vi.fn().mockResolvedValue(enabled),
    register: vi.fn().mockResolvedValue(undefined),
    login: vi.fn().mockResolvedValue(undefined),
  };
  TestBed.configureTestingModule({
    imports: [RegisterPage],
    providers: [provideRouter([]), { provide: AuthService, useValue: auth }],
  });
  const fixture = TestBed.createComponent(RegisterPage);
  return { fixture, page: fixture.componentInstance, auth };
}

describe('RegisterPage', () => {
  it('muestra el aviso cuando el registro está cerrado', async () => {
    const { fixture } = setup(false);
    await fixture.whenStable();
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('deshabilitado');
    expect(el.querySelector('form')).toBeNull();
  });

  it('exige contraseñas iguales y de al menos 10 caracteres', async () => {
    const { page } = setup(true);
    page.form.setValue({ email: 'a@b.pe', password: 'corta', confirm: 'corta' });
    expect(page.form.invalid).toBe(true);
    page.form.setValue({ email: 'a@b.pe', password: 'larga-1234', confirm: 'otra-12345' });
    expect(page.form.hasError('mismatch')).toBe(true);
    page.form.setValue({ email: 'a@b.pe', password: 'larga-1234', confirm: 'larga-1234' });
    expect(page.form.valid).toBe(true);
  });

  it('registra, inicia sesión y entra a la app', async () => {
    const { fixture, page, auth } = setup(true);
    await fixture.whenStable();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    page.form.setValue({ email: 'luis@test.pe', password: 'larga-1234', confirm: 'larga-1234' });
    await page.submit();
    expect(auth.register).toHaveBeenCalledWith('luis@test.pe', 'larga-1234');
    expect(auth.login).toHaveBeenCalledWith('luis@test.pe', 'larga-1234', true);
    expect(navigate).toHaveBeenCalledWith('/');
  });

  it('muestra el error si el correo ya existe', async () => {
    const { fixture, page, auth } = setup(true);
    await fixture.whenStable();
    auth.register.mockRejectedValue(new HttpErrorResponse({ status: 409 }));
    page.form.setValue({ email: 'luis@test.pe', password: 'larga-1234', confirm: 'larga-1234' });
    await page.submit();
    expect(page.error()).toContain('ya tiene una cuenta');
    expect(auth.login).not.toHaveBeenCalled();
  });
});

describe('registerError', () => {
  it('traduce los códigos del backend', () => {
    expect(registerError(new HttpErrorResponse({ status: 403 }))).toContain('deshabilitado');
    expect(registerError(new HttpErrorResponse({ status: 422 }))).toContain('10 caracteres');
    expect(registerError(new HttpErrorResponse({ status: 429, error: { detail: 'Espera' } }))).toBe('Espera');
    expect(registerError(new HttpErrorResponse({ status: 0 }))).toContain('conectar');
  });
});
