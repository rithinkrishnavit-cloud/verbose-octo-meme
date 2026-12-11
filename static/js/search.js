document.addEventListener('DOMContentLoaded', function() {
    initProductFilters();
    initViewToggle();
    initSortSelect();
});

function initProductFilters() {
    const filterForms = document.querySelectorAll('.filter-group form, .sidebar form');
    filterForms.forEach(form => {
        const inputs = form.querySelectorAll('input[type="checkbox"], input[type="radio"], select');
        inputs.forEach(input => {
            input.addEventListener('change', function() {
                form.submit();
            });
        });
    });

    const priceInputs = document.querySelectorAll('.price-input');
    priceInputs.forEach(input => {
        input.addEventListener('blur', function() {
            const form = this.closest('form');
            if (form) form.submit();
        });

        input.addEventListener('keydown', function(e) {
            if (e.key === 'Enter') {
                const form = this.closest('form');
                if (form) form.submit();
            }
        });
    });

    const clearFiltersBtn = document.querySelector('.clear-filters');
    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener('click', function(e) {
            e.preventDefault();
            const url = new URL(window.location.href);
            url.search = '';
            window.location.href = url.toString();
        });
    }
}

function initViewToggle() {
    const viewButtons = document.querySelectorAll('.view-btn');
    const productsGrid = document.querySelector('.products-grid');

    if (!viewButtons.length || !productsGrid) return;

    const savedView = localStorage.getItem('productView') || 'grid';
    setView(savedView);

    viewButtons.forEach(btn => {
        btn.addEventListener('click', function() {
            const view = this.dataset.view;
            if (view) {
                setView(view);
                localStorage.setItem('productView', view);
            }
        });
    });

    function setView(view) {
        viewButtons.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.view === view);
            btn.setAttribute('aria-pressed', btn.dataset.view === view);
        });

        if (view === 'list') {
            productsGrid.classList.add('list-view');
        } else {
            productsGrid.classList.remove('list-view');
        }
    }
}

function initSortSelect() {
    const sortSelect = document.querySelector('.sort-select');
    if (!sortSelect) return;

    sortSelect.addEventListener('change', function() {
        const url = new URL(window.location.href);
        url.searchParams.set('sort', this.value);
        window.location.href = url.toString();
    });

    const urlParams = new URLSearchParams(window.location.search);
    const currentSort = urlParams.get('sort');
    if (currentSort) {
        sortSelect.value = currentSort;
    }
}

function initProductSearch() {
    const searchForm = document.querySelector('.search-form');
    if (!searchForm) return;

    const searchInput = searchForm.querySelector('input[name="q"]');
    if (!searchInput) return;

    let debounceTimer;
    searchInput.addEventListener('input', function() {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
            if (this.value.length >= 2) {
                showSearchSuggestions(this.value);
            } else {
                hideSearchSuggestions();
            }
        }, 300);
    });

    document.addEventListener('click', function(e) {
        if (!e.target.closest('.search-form')) {
            hideSearchSuggestions();
        }
    });
}

function showSearchSuggestions(query) {
    let suggestionsContainer = document.querySelector('.search-suggestions');
    if (!suggestionsContainer) {
        suggestionsContainer = document.createElement('div');
        suggestionsContainer.className = 'search-suggestions';
        document.querySelector('.search-form').appendChild(suggestionsContainer);
    }

    suggestionsContainer.innerHTML = '<div class="search-suggestions-loading">Searching...</div>';
    suggestionsContainer.style.display = 'block';

    fetch(`/search/suggestions/?q=${encodeURIComponent(query)}`, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
    .then(response => response.json())
    .then(data => {
        if (data.suggestions && data.suggestions.length > 0) {
            suggestionsContainer.innerHTML = data.suggestions.map(item => `
                <a href="${item.url}" class="search-suggestion-item">
                    <img src="${item.image}" alt="${item.name}" class="suggestion-image">
                    <div class="suggestion-details">
                        <span class="suggestion-name">${item.name}</span>
                        <span class="suggestion-price">${item.price}</span>
                    </div>
                </a>
            `).join('');
        } else {
            suggestionsContainer.innerHTML = '<div class="search-suggestions-empty">No products found</div>';
        }
    })
    .catch(() => {
        suggestionsContainer.innerHTML = '<div class="search-suggestions-error">Error loading suggestions</div>';
    });
}

function hideSearchSuggestions() {
    const suggestionsContainer = document.querySelector('.search-suggestions');
    if (suggestionsContainer) {
        suggestionsContainer.style.display = 'none';
    }
}

const searchStyles = document.createElement('style');
searchStyles.textContent = `
    .search-suggestions {
        position: absolute;
        top: 100%;
        left: 0;
        right: 0;
        background: var(--white);
        border: 1px solid var(--muted-color);
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-lg);
        margin-top: var(--spacing-xs);
        max-height: 400px;
        overflow-y: auto;
        z-index: var(--z-dropdown);
        display: none;
    }

    .search-suggestion-item {
        display: flex;
        align-items: center;
        gap: var(--spacing-md);
        padding: var(--spacing-md);
        text-decoration: none;
        color: inherit;
        transition: background-color var(--transition-fast);
    }

    .search-suggestion-item:hover {
        background-color: var(--secondary-color);
    }

    .suggestion-image {
        width: 50px;
        height: 50px;
        object-fit: cover;
        border-radius: var(--radius-md);
        flex-shrink: 0;
    }

    .suggestion-details {
        display: flex;
        flex-direction: column;
        gap: var(--spacing-xs);
        min-width: 0;
    }

    .suggestion-name {
        font-size: var(--fs-sm);
        font-weight: 500;
        color: var(--text-color);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    .suggestion-price {
        font-size: var(--fs-sm);
        font-weight: 600;
        color: var(--primary-color);
    }

    .search-suggestions-loading,
    .search-suggestions-empty,
    .search-suggestions-error {
        padding: var(--spacing-lg);
        text-align: center;
        font-size: var(--fs-sm);
        color: var(--text-muted);
    }
`;
document.head.appendChild(searchStyles);