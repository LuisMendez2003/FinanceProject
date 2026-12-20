import { HttpErrorResponse } from '@angular/common/http';
import {
  AfterViewInit,
  Component,
  ElementRef,
  NgZone,
  ViewChild,
  inject,
  signal,
} from '@angular/core';
import { Router } from '@angular/router';
import { GOOGLE_CLIENT_ID } from '../../core/api.config';
import { AuthService } from '../../core/auth.service';

declare const google: any;

@Component({
  selector: 'app-google-button',
  templateUrl: './google-button.component.html',
  styleUrl: './google-button.component.scss',
})
export class GoogleButtonComponent implements AfterViewInit {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly zone = inject(NgZone);

  @ViewChild('host') host!: ElementRef<HTMLDivElement>;
  readonly error = signal<string | null>(null);

  ngAfterViewInit(): void {
    const init = () => {
      // El script de Google carga de forma asíncrona; reintentamos hasta que exista.
      if (typeof google === 'undefined') {
        setTimeout(init, 200);
        return;
      }
      google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: (response: { credential: string }) =>
          this.zone.run(() => void this.onCredential(response.credential)),
      });
      google.accounts.id.renderButton(this.host.nativeElement, {
        theme: 'outline',
        size: 'large',
        shape: 'pill',
        text: 'continue_with',
        // Mismo ancho que el formulario: el botón de Google acepta píxeles, no porcentajes.
        width: Math.min(this.host.nativeElement.offsetWidth, 400),
      });
    };
    init();
  }

  private async onCredential(credential: string): Promise<void> {
    this.error.set(null);
    try {
      await this.auth.loginWithGoogle(credential);
      await this.router.navigateByUrl('/');
    } catch (e) {
      this.error.set(this.messageFor(e));
    }
  }

  private messageFor(e: unknown): string {
    if (e instanceof HttpErrorResponse && e.status === 403) {
      return String(e.error?.detail ?? 'Acceso no permitido');
    }
    if (e instanceof HttpErrorResponse && e.status === 401) {
      return 'No se pudo verificar tu cuenta de Google';
    }
    return 'No se pudo iniciar sesión con Google';
  }
}