import { CanDeactivateFn } from '@angular/router';

export interface HasUnsaved {
  hasUnsaved(): boolean;
}

export const unsavedGuard: CanDeactivateFn<HasUnsaved> = (component) =>
  !component.hasUnsaved() || confirm('Tienes cambios sin guardar. ¿Salir de todas formas?');