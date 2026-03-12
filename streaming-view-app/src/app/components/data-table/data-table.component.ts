import { Component, inject, signal, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AgGridAngular } from 'ag-grid-angular';
import {
  ColDef,
  GridReadyEvent,
  GridApi,
  PaginationChangedEvent,
  ModuleRegistry,
  ClientSideRowModelModule,
  PaginationModule,
  TextFilterModule,
  NumberFilterModule,
} from 'ag-grid-community';
import { DataService, ExportJob } from '../../services/data.service';

// Register AG Grid modules
ModuleRegistry.registerModules([
  ClientSideRowModelModule,
  PaginationModule,
  TextFilterModule,
  NumberFilterModule,
]);

@Component({
  selector: 'app-data-table',
  standalone: true,
  imports: [CommonModule, AgGridAngular],
  templateUrl: './data-table.component.html',
  styleUrl: './data-table.component.css'
})
export class DataTableComponent implements OnInit, OnDestroy {
  private dataService = inject(DataService);
  private gridApi!: GridApi;

  // Data signals
  rowData = signal<any[]>([]);
  columnDefs = signal<ColDef[]>([]);
  loading = signal(false);
  error = signal<string | null>(null);
  totalRows = signal(0);

  // Pagination
  currentPage = signal(1);
  pageSize = signal(100);

  // Export signals
  exporting = signal(false);
  exportJob = signal<ExportJob | null>(null);
  private exportPollInterval: any;

  // AG Grid default settings
  defaultColDef: ColDef = {
    sortable: true,
    filter: true,
    resizable: true,
    minWidth: 100,
  };

  ngOnInit() {
    this.loadData();
  }

  ngOnDestroy() {
    if (this.exportPollInterval) {
      clearInterval(this.exportPollInterval);
    }
  }

  onGridReady(params: GridReadyEvent) {
    this.gridApi = params.api;
    this.gridApi.sizeColumnsToFit();
  }

  onPaginationChanged(event: PaginationChangedEvent) {
    if (this.gridApi) {
      const newPage = this.gridApi.paginationGetCurrentPage() + 1;
      if (newPage !== this.currentPage()) {
        this.currentPage.set(newPage);
        this.loadData();
      }
    }
  }

  loadData() {
    this.loading.set(true);
    this.error.set(null);

    this.dataService.getData(this.currentPage(), this.pageSize()).subscribe({
      next: (response) => {
        this.rowData.set(response.rows);
        this.totalRows.set(response.totalRows);

        // Auto-generate columns from first row
        if (response.rows.length > 0 && this.columnDefs().length === 0) {
          const cols: ColDef[] = Object.keys(response.rows[0]).map(key => ({
            field: key,
            headerName: this.formatHeader(key),
            filter: this.getFilterType(response.rows[0][key]),
          }));
          this.columnDefs.set(cols);
        }

        this.loading.set(false);

        // Resize columns after data loads
        setTimeout(() => {
          if (this.gridApi) {
            this.gridApi.sizeColumnsToFit();
          }
        }, 0);
      },
      error: (err) => {
        this.error.set('Failed to load data. Make sure the backend is running on localhost:8000');
        this.loading.set(false);
        console.error('Error loading data:', err);
      }
    });
  }

  private formatHeader(key: string): string {
    return key
      .replace(/_/g, ' ')
      .replace(/([A-Z])/g, ' $1')
      .replace(/^./, str => str.toUpperCase())
      .trim();
  }

  private getFilterType(value: any): string {
    if (typeof value === 'number') return 'agNumberColumnFilter';
    return 'agTextColumnFilter';
  }

  goToPage(page: number) {
    const totalPages = Math.ceil(this.totalRows() / this.pageSize());
    if (page >= 1 && page <= totalPages) {
      this.currentPage.set(page);
      this.loadData();
    }
  }

  nextPage() {
    this.goToPage(this.currentPage() + 1);
  }

  prevPage() {
    this.goToPage(this.currentPage() - 1);
  }

  changePageSize(event: Event) {
    const select = event.target as HTMLSelectElement;
    this.pageSize.set(Number(select.value));
    this.currentPage.set(1);
    this.loadData();
  }

  // Export functionality
  startExport(format: 'csv' | 'json') {
    this.exporting.set(true);
    this.exportJob.set(null);

    this.dataService.startExport(format).subscribe({
      next: (response) => {
        this.pollExportStatus(response.job_id);
      },
      error: (err) => {
        this.exporting.set(false);
        console.error('Error starting export:', err);
      }
    });
  }

  private pollExportStatus(jobId: string) {
    this.exportPollInterval = setInterval(() => {
      this.dataService.getExportStatus(jobId).subscribe({
        next: (job) => {
          this.exportJob.set(job);

          if (job.status === 'ready' || job.status === 'failed') {
            clearInterval(this.exportPollInterval);
            this.exporting.set(false);

            if (job.status === 'ready') {
              this.downloadFile(jobId);
            }
          }
        },
        error: (err) => {
          clearInterval(this.exportPollInterval);
          this.exporting.set(false);
          console.error('Error polling export status:', err);
        }
      });
    }, 1000);
  }

  downloadFile(jobId: string) {
    const url = this.dataService.getDownloadUrl(jobId);
    const link = document.createElement('a');
    link.href = url;
    link.download = '';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  get totalPages(): number {
    return Math.ceil(this.totalRows() / this.pageSize());
  }

  get startRow(): number {
    return (this.currentPage() - 1) * this.pageSize() + 1;
  }

  get endRow(): number {
    return Math.min(this.currentPage() * this.pageSize(), this.totalRows());
  }
}
