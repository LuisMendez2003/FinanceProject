import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { API_URL } from './api.config';
import { CardSummary, PendingReport } from './models';

@Injectable({ providedIn: 'root' })
export class ReportsApi {
  private readonly http = inject(HttpClient);

  cards() {
    return this.http.get<CardSummary[]>(`${API_URL}/reports/cards`);
  }

  pending() {
    return this.http.get<PendingReport>(`${API_URL}/reports/pending`);
  }
}