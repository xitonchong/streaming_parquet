import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface DataResponse {
  totalRows: number;
  rows: Record<string, any>[];
}

export interface ExportJob {
  job_id: string;
  status: 'pending' | 'processing' | 'ready' | 'failed';
  format: 'csv' | 'json';
  rows_written: number;
  created_at: string;
  file_size?: number;
  file_size_mb?: number;
  download_url?: string;
  error?: string;
}

export interface ExportStartResponse {
  job_id: string;
  status: string;
  message: string;
}

@Injectable({
  providedIn: 'root'
})
export class DataService {
  private http = inject(HttpClient);
  private baseUrl = 'http://localhost:8000/api';

  getData(page: number = 1, pageSize: number = 100): Observable<DataResponse> {
    return this.http.get<DataResponse>(`${this.baseUrl}/data`, {
      params: { page: page.toString(), pageSize: pageSize.toString() }
    });
  }

  startExport(format: 'csv' | 'json' = 'csv'): Observable<ExportStartResponse> {
    return this.http.post<ExportStartResponse>(`${this.baseUrl}/data/export`, null, {
      params: { format }
    });
  }

  getExportStatus(jobId: string): Observable<ExportJob> {
    return this.http.get<ExportJob>(`${this.baseUrl}/data/export/${jobId}/status`);
  }

  getDownloadUrl(jobId: string): string {
    return `${this.baseUrl}/data/export/${jobId}/download`;
  }
}
