import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface DataResponse {
  totalRows: number;
  rows: Record<string, any>[];
}

export interface FilterCondition {
  type: string;
  filter?: string | number;
  filterTo?: string | number;
}

export interface ColumnFilter {
  filterType: string;
  type?: string;
  filter?: string | number;
  filterTo?: string | number;
  operator?: 'AND' | 'OR';
  conditions?: FilterCondition[];
}

export interface SortItem {
  colId: string;
  sort: 'asc' | 'desc';
}

export interface DataRequest {
  page: number;
  pageSize: number;
  filterModel?: Record<string, ColumnFilter>;
  sortModel?: SortItem[];
}

export interface ExportRequest extends DataRequest {
  format: 'csv' | 'json';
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

  getData(request: DataRequest): Observable<DataResponse> {
    return this.http.post<DataResponse>(`${this.baseUrl}/data`, request);
  }

  startExport(request: ExportRequest): Observable<ExportStartResponse> {
    return this.http.post<ExportStartResponse>(`${this.baseUrl}/data/export`, request);
  }

  getExportStatus(jobId: string): Observable<ExportJob> {
    return this.http.get<ExportJob>(`${this.baseUrl}/data/export/${jobId}/status`);
  }

  getDownloadUrl(jobId: string): string {
    return `${this.baseUrl}/data/export/${jobId}/download`;
  }
}
