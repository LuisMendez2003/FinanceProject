import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { API_URL } from './api.config';
import {
  Card,
  FixedItem,
  FixedSummary,
  IncomeMonth,
  ImportSummary,
  InstallmentRow,
  Payment,
  Purchase,
} from './models';

type Query = Record<string, string | number | boolean | null | undefined>;

function toParams(query: Query = {}): HttpParams {
  let params = new HttpParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== null && value !== undefined && value !== '') {
      params = params.set(key, String(value));
    }
  }
  return params;
}

@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);

  private get<T>(path: string, query?: Query): Promise<T> {
    return firstValueFrom(this.http.get<T>(`${API_URL}${path}`, { params: toParams(query) }));
  }

  private send<T>(
    method: 'POST' | 'PATCH' | 'PUT' | 'DELETE',
    path: string,
    body?: object,
    query?: Query,
  ): Promise<T> {
    return firstValueFrom(
      this.http.request<T>(method, `${API_URL}${path}`, { body, params: toParams(query) }),
    );
  }

  // Cuenta
  me() {
    return this.get<{ id: number; email: string }>('/auth/me');
  }
  changePassword(body: object) {
    return this.send<{ access_token: string }>('POST', '/auth/change-password', body);
  }
  logoutAll() {
    return this.send<void>('POST', '/auth/logout-all');
  }

  // Tarjetas
  listCards() {
    return this.get<Card[]>('/cards');
  }
  createCard(body: object) {
    return this.send<Card>('POST', '/cards', body);
  }
  updateCard(id: number, body: object) {
    return this.send<Card>('PATCH', `/cards/${id}`, body);
  }

  // Compras
  listPurchases(query: Query) {
    return this.get<Purchase[]>('/purchases', query);
  }
  listCategories() {
    return this.get<string[]>('/purchases/categories');
  }
  createPurchase(body: object) {
    return this.send<Purchase>('POST', '/purchases', body);
  }
  createPurchases(items: object[]) {
    return this.send<Purchase[]>('POST', '/purchases/bulk', { items });
  }
  updatePurchase(id: number, body: object, force: boolean) {
    return this.send<Purchase>('PATCH', `/purchases/${id}`, body, { force });
  }
  annulPurchase(id: number, force: boolean) {
    return this.send<void>('DELETE', `/purchases/${id}`, undefined, { force });
  }
  restorePurchase(id: number) {
    return this.send<Purchase>('POST', `/purchases/${id}/restore`);
  }

  // Cuotas
  listInstallments(query: Query) {
    return this.get<InstallmentRow[]>('/installments', query);
  }
  updateInstallment(id: number, body: object) {
    return this.send<InstallmentRow>('PATCH', `/installments/${id}`, body);
  }

  // Pagos
  listPayments() {
    return this.get<Payment[]>('/payments', { limit: 200 });
  }
  createPayment(body: object) {
    return this.send<Payment>('POST', '/payments', body);
  }
  payInstallments(body: object) {
    return this.send<Payment>('POST', '/payments/pay-installments', body);
  }
  payMonth(body: object) {
    return this.send<Payment>('POST', '/payments/pay-month', body);
  }
  deletePayment(id: number) {
    return this.send<void>('DELETE', `/payments/${id}`);
  }

  // Ingresos
  incomeYear(year: number) {
    return this.get<IncomeMonth[]>('/income', { year });
  }
  createIncomeYear(body: object) {
    return this.send<IncomeMonth[]>('POST', '/income/year', body);
  }
  updateIncome(id: number, body: object) {
    return this.send<IncomeMonth>('PATCH', `/income/${id}`, body);
  }

  // Gastos fijos
  fixedSummary(month: string) {
    return this.get<FixedSummary>('/fixed-expenses/summary', { month });
  }
  createFixed(body: object) {
    return this.send<FixedItem>('POST', '/fixed-expenses', body);
  }
  updateFixed(id: number, body: object) {
    return this.send<FixedItem>('PATCH', `/fixed-expenses/${id}`, body);
  }
  deactivateFixed(id: number) {
    return this.send<void>('DELETE', `/fixed-expenses/${id}`);
  }
  saveFixedRecord(id: number, body: object) {
    return this.send<FixedItem>('PUT', `/fixed-expenses/${id}/records`, body);
  }

  // Exportar e importar
  async download(path: string, filename: string): Promise<void> {
    const blob = await firstValueFrom(this.http.get(`${API_URL}${path}`, { responseType: 'blob' }));
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  importExcel(file: File) {
    const body = new FormData();
    body.append('file', file);
    return firstValueFrom(this.http.post<ImportSummary>(`${API_URL}/import/excel`, body));
  }
}