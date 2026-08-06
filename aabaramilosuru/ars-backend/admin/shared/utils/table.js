/* ========================================
   Table - Table Helper Functions
   ======================================== */

const Table = {
    // Default config
    config: {
        pageSize: CONFIG.DEFAULT_PAGE_SIZE,
        page: 1,
        total: 0,
        data: []
    },
    
    // Create table instance
    create: function(options = {}) {
        const instance = Object.create(this);
        instance.config = { ...this.config, ...options };
        return instance;
    },
    
    // Render table
    render: function(container, columns, data) {
        if (!container) return;
        
        this.config.data = data;
        this.config.total = data.length;
        
        const table = document.createElement('table');
        table.className = 'data-table';
        
        // Header
        const thead = document.createElement('thead');
        const headerRow = document.createElement('tr');
        
        columns.forEach(col => {
            const th = document.createElement('th');
            th.textContent = col.title || '';
            th.style.width = col.width || 'auto';
            
            if (col.sortable) {
                th.classList.add('table-sortable');
                th.dataset.sort = col.key;
                th.addEventListener('click', () => this.sort(col.key));
            }
            
            headerRow.appendChild(th);
        });
        
        thead.appendChild(headerRow);
        table.appendChild(thead);
        
        // Body
        const tbody = document.createElement('tbody');
        
        if (data.length === 0) {
            const tr = document.createElement('tr');
            const td = document.createElement('td');
            td.colSpan = columns.length;
            td.className = 'table-empty';
            td.innerHTML = `
                <div class="empty-state">
                    <svg class="empty-state-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="10"></circle>
                        <line x1="12" y1="8" x2="12" y2="12"></line>
                        <line x1="12" y1="16" x2="12.01" y2="16"></line>
                    </svg>
                    <p class="empty-state-title">No data found</p>
                </div>
            `;
            tr.appendChild(td);
            tbody.appendChild(tr);
        } else {
            data.forEach((row, index) => {
                const tr = document.createElement('tr');
                tr.style.animationDelay = `${index * 0.05}s`;
                tr.classList.add('stagger-item');
                
                columns.forEach(col => {
                    const td = document.createElement('td');
                    
                    if (col.render) {
                        td.innerHTML = col.render(row[col.key], row);
                    } else {
                        td.textContent = row[col.key] ?? '-';
                    }
                    
                    tr.appendChild(td);
                });
                
                tbody.appendChild(tr);
            });
        }
        
        table.appendChild(tbody);
        container.innerHTML = '';
        container.appendChild(table);
        
        // Add animation
        this.animateRows();
    },
    
    // Animate table rows
    animateRows: function() {
        const rows = document.querySelectorAll('.data-table tbody tr');
        rows.forEach((row, index) => {
            row.style.opacity = '0';
            row.style.transform = 'translateY(10px)';
            
            setTimeout(() => {
                row.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
                row.style.opacity = '1';
                row.style.transform = 'translateY(0)';
            }, index * 50);
        });
    },
    
    // Sort table
    sort: function(key) {
        const sorted = [...this.config.data].sort((a, b) => {
            if (a[key] < b[key]) return -1;
            if (a[key] > b[key]) return 1;
            return 0;
        });
        
        this.config.data = sorted;
        this.render(document.querySelector('.data-table'), this.config.columns, sorted);
    },
    
    // Paginate
    paginate: function(page = 1, pageSize = this.config.pageSize) {
        const start = (page - 1) * pageSize;
        const end = start + pageSize;
        return this.config.data.slice(start, end);
    },
    
    // Render pagination
    renderPagination: function(container, options = {}) {
        if (!container) return;
        
        const { page = 1, total = this.config.total, pageSize = this.config.pageSize, onPageChange = () => {} } = options;
        
        const totalPages = Math.ceil(total / pageSize);
        
        if (totalPages <= 1) {
            container.innerHTML = '';
            return;
        }
        
        const pagination = document.createElement('div');
        pagination.className = 'pagination';
        
        // Previous button
        const prevBtn = document.createElement('button');
        prevBtn.className = 'pagination-btn';
        prevBtn.textContent = 'Previous';
        prevBtn.disabled = page === 1;
        prevBtn.addEventListener('click', () => onPageChange(page - 1));
        pagination.appendChild(prevBtn);
        
        // Page numbers
        const pageNumbers = document.createElement('div');
        pageNumbers.className = 'page-numbers';
        
        for (let i = 1; i <= totalPages; i++) {
            if (i === 1 || i === totalPages || (i >= page - 2 && i <= page + 2)) {
                const pageBtn = document.createElement('button');
                pageBtn.className = `page-number ${i === page ? 'active' : ''}`;
                pageBtn.textContent = i;
                pageBtn.addEventListener('click', () => onPageChange(i));
                pageNumbers.appendChild(pageBtn);
            } else if (i === page - 3 || i === page + 3) {
                const ellipsis = document.createElement('span');
                ellipsis.className = 'page-ellipsis';
                ellipsis.textContent = '...';
                pageNumbers.appendChild(ellipsis);
            }
        }
        
        pagination.appendChild(pageNumbers);
        
        // Next button
        const nextBtn = document.createElement('button');
        nextBtn.className = 'pagination-btn';
        nextBtn.textContent = 'Next';
        nextBtn.disabled = page === totalPages;
        nextBtn.addEventListener('click', () => onPageChange(page + 1));
        pagination.appendChild(nextBtn);
        
        container.innerHTML = '';
        container.appendChild(pagination);
    },
    
    // Render info
    renderInfo: function(container, options = {}) {
        if (!container) return;
        
        const { page = 1, total = this.config.total, pageSize = this.config.pageSize } = options;
        
        const start = (page - 1) * pageSize + 1;
        const end = Math.min(page * pageSize, total);
        
        container.innerHTML = `Showing <span>${start}</span> to <span>${end}</span> of <span>${total}</span> entries`;
    },
    
    // Filter data
    filter: function(data, filters) {
        return data.filter(row => {
            for (const [key, value] of Object.entries(filters)) {
                if (value && row[key]?.toString().toLowerCase().includes(value.toLowerCase()) === false) {
                    return false;
                }
            }
            return true;
        });
    },
    
    // Search
    search: function(data, query, columns) {
        if (!query) return data;
        
        const lowerQuery = query.toLowerCase();
        
        return data.filter(row => {
            return columns.some(col => {
                const value = row[col.key]?.toString().toLowerCase();
                return value?.includes(lowerQuery);
            });
        });
    },
    
    // Export to CSV
    exportToCSV: function(filename = 'export.csv') {
        const headers = this.config.columns.map(col => col.title);
        const rows = this.config.data.map(row => 
            this.config.columns.map(col => {
                const value = row[col.key] ?? '';
                return typeof value === 'string' ? `"${value.replace(/"/g, '""')}"` : value;
            }).join(',')
        );
        
        const csv = [headers.join(','), ...rows].join('\n');
        
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
    },
    
    // Get selected rows
    getSelected: function() {
        const checkboxes = document.querySelectorAll('.data-table tbody input[type="checkbox"]:checked');
        return Array.from(checkboxes).map(cb => cb.value);
    },
    
    // Select all
    selectAll: function(source) {
        const checkboxes = document.querySelectorAll('.data-table tbody input[type="checkbox"]');
        checkboxes.forEach(cb => cb.checked = source.checked);
    }
};

// Export
window.Table = Table;