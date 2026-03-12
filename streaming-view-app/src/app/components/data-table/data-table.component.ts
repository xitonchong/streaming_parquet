import { Component, inject, signal, computed, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { DataService, DataResponse, ExportJob } from '../../services/data.service';

@Component({
  selector: 'app-data-table',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './data-table.component.html',
  styleUrl: './data-table.component.css'
})
export class DataTableComponent implements OnInit, OnDestroy {
  private dataService = inject(DataService);

  // Data signals
  rows = signal<Record<string, any>[]>([]);
  columns = signal<string[]>([]);
  totalRows = signal(0);
  loading = signal(false);
  error = signal<string | null>(null);

  // Pagination signals
  currentPage = signal(1);
  pageSize = signal(100);
  pageSizeOptions = [25, 50, 100, 250, 500];

  // Export signals
  exporting = signal(false);
  exportJob = signal<ExportJob | null>(null);
  private exportPollInterval: any;

  // Computed values
  totalPages = computed(() => Math.ceil(this.totalRows() / this.pageSize()));
  startRow = computed(() => (this.currentPage() - 1) * this.pageSize() + 1);
  endRow = computed(() => Math.min(this.currentPage() * this.pageSize(), this.totalRows()));

  ngOnInit() {
    this.loadData();
  }

  ngOnDestroy() {
    if (this.exportPollInterval) {
      clearInterval(this.exportPollInterval);
    }
  }

  loadData() {
    this.loading.set(true);
    this.error.set(null);

    this.dataService.getData(this.currentPage(), this.pageSize()).subscribe({
      next: (response: DataResponse) => {
        this.rows.set(response.rows);
        this.totalRows.set(response.totalRows);

        if (response.rows.length > 0) {
          this.columns.set(Object.keys(response.rows[0]));
        }
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set('Failed to load data. Make sure the backend is running.');
        this.loading.set(false);
        console.error('Error loading data:', err);
      }
    });
  }

  goToPage(page: number) {
    if (page >= 1 && page <= this.totalPages()) {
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

  firstPage() {
    this.goToPage(1);
  }

  lastPage() {
    this.goToPage(this.totalPages());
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

  getVisiblePages(): number[] {
    const total = this.totalPages();
    const current = this.currentPage();
    const pages: number[] = [];

    let start = Math.max(1, current - 2);
    let end = Math.min(total, current + 2);

    if (end - start < 4) {
      if (start === 1) {
        end = Math.min(total, start + 4);
      } else {
        start = Math.max(1, end - 4);
      }
    }

    for (let i = start; i <= end; i++) {
      pages.push(i);
    }

    return pages;
  }
}
