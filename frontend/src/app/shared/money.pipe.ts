import { Pipe, PipeTransform } from '@angular/core';

@Pipe({ name: 'money' })
export class MoneyPipe implements PipeTransform {
  private readonly format = new Intl.NumberFormat('es-PE', { style: 'currency', currency: 'PEN' });

  transform(value: string | number | null | undefined): string {
    return value === null || value === undefined ? '' : this.format.format(Number(value));
  }
}