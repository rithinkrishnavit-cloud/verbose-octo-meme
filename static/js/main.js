document.addEventListener('DOMContentLoaded', function() {
    initNavbar();
    initSearch();
    initMobileMenu();
    initDropdowns();
    initMessages();
    initSmoothScroll();
    initQuantityInputs();
    initPasswordToggles();
    initSidebarToggle();
});

function initNavbar() {
    const navbar = document.querySelector('.navbar');
    if (!navbar) return;

    let lastScrollY = window.scrollY;
    let ticking = false;

    function updateNavbar() {
        if (window.scrollY > 20) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
        lastScrollY = window.scrollY;
        ticking = false;
    }

    window.addEventListener('scroll', function() {
        if (!ticking) {
            requestAnimationFrame(updateNavbar);
            ticking = true;
        }
    }, { passive: true });
}

function initSearch() {
    const searchBtn = document.getElementById('searchBtn');
    const searchClose = document.getElementById('searchClose');
    const searchOverlay = document.getElementById('searchOverlay');
    const searchInput = document.getElementById('searchInput');

    if (!searchBtn || !searchOverlay) return;

    function openSearch() {
        searchOverlay.classList.add('active');
        searchBtn.setAttribute('aria-expanded', 'true');
        document.body.style.overflow = 'hidden';
        setTimeout(() => searchInput?.focus(), 100);
    }

    function closeSearch() {
        searchOverlay.classList.remove('active');
        searchBtn.setAttribute('aria-expanded', 'false');
        document.body.style.overflow = '';
        if (searchInput) searchInput.value = '';
    }

    searchBtn.addEventListener('click', openSearch);
    searchClose?.addEventListener('click', closeSearch);

    searchOverlay?.addEventListener('click', function(e) {
        if (e.target === searchOverlay) {
            closeSearch();
        }
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && searchOverlay?.classList.contains('active')) {
            closeSearch();
        }
    });
}

function initMobileMenu() {
    const mobileMenuBtn = document.getElementById('mobileMenuBtn');
    const mobileMenuClose = document.getElementById('mobileMenuClose');
    const mobileMenu = document.getElementById('mobileMenu');
    const mobileOverlay = document.getElementById('mobileOverlay');

    if (!mobileMenuBtn || !mobileMenu) return;

    function openMenu() {
        mobileMenu.classList.add('active');
        mobileOverlay?.classList.add('active');
        mobileMenuBtn.setAttribute('aria-expanded', 'true');
        mobileMenu.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
    }

    function closeMenu() {
        mobileMenu.classList.remove('active');
        mobileOverlay?.classList.remove('active');
        mobileMenuBtn.setAttribute('aria-expanded', 'false');
        mobileMenu.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
        closeAllMobileDropdowns();
    }

    mobileMenuBtn.addEventListener('click', function() {
        if (mobileMenu.classList.contains('active')) {
            closeMenu();
        } else {
            openMenu();
        }
    });

    mobileMenuClose?.addEventListener('click', closeMenu);
    mobileOverlay?.addEventListener('click', closeMenu);

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && mobileMenu?.classList.contains('active')) {
            closeMenu();
        }
    });

    const dropdownToggles = mobileMenu.querySelectorAll('.mobile-dropdown-toggle');
    dropdownToggles.forEach(toggle => {
        toggle.addEventListener('click', function() {
            const parent = this.closest('.mobile-has-dropdown');
            const isExpanded = parent.getAttribute('aria-expanded') === 'true';
            parent.setAttribute('aria-expanded', !isExpanded);
        });
    });
}

function closeAllMobileDropdowns() {
    document.querySelectorAll('.mobile-has-dropdown[aria-expanded="true"]').forEach(item => {
        item.setAttribute('aria-expanded', 'false');
    });
}

function initDropdowns() {
    const dropdowns = document.querySelectorAll('.has-dropdown, .nav-icon-wrapper.has-dropdown');
    const accountDropdown = document.getElementById('accountDropdown');

    document.addEventListener('click', function(e) {
        if (accountDropdown && !accountDropdown.contains(e.target)) {
            // Handled by CSS hover
        }
    });

    dropdowns.forEach(dropdown => {
        dropdown.addEventListener('mouseleave', function() {
            this.querySelector('.dropdown-menu')?.classList.remove('show');
        });
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            document.querySelectorAll('.dropdown-menu.show').forEach(menu => {
                menu.classList.remove('show');
            });
        }
    });
}

function initMessages() {
    const messagesContainer = document.querySelector('.messages-container');
    if (!messagesContainer) return;

    messagesContainer.querySelectorAll('.message-close').forEach(btn => {
        btn.addEventListener('click', function() {
            const message = this.closest('.message');
            if (message) {
                message.style.animation = 'slideIn 0.3s ease reverse';
                setTimeout(() => message.remove(), 300);
            }
        });
    });

    setTimeout(() => {
        messagesContainer.querySelectorAll('.message').forEach(message => {
            message.style.animation = 'slideIn 0.3s ease reverse';
            setTimeout(() => message.remove(), 300);
        });
    }, 5000);
}

function initSmoothScroll() {
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            const targetId = this.getAttribute('href');
            if (targetId === '#') return;

            const target = document.querySelector(targetId);
            if (target) {
                e.preventDefault();
                const navbar = document.querySelector('.navbar');
                const offset = navbar ? navbar.offsetHeight : 0;
                const targetPosition = target.getBoundingClientRect().top + window.pageYOffset - offset;

                window.scrollTo({
                    top: targetPosition,
                    behavior: 'smooth'
                });
            }
        });
    });
}

function initQuantityInputs() {
    document.querySelectorAll('.quantity-form').forEach(form => {
        const input = form.querySelector('.qty-input');
        const minusBtn = form.querySelector('.qty-btn:first-child');
        const plusBtn = form.querySelector('.qty-btn:last-child');

        if (!input || !minusBtn || !plusBtn) return;

        const min = parseInt(input.min) || 1;
        const max = parseInt(input.max) || 99;

        function updateButtons() {
            const value = parseInt(input.value) || min;
            minusBtn.disabled = value <= min;
            plusBtn.disabled = value >= max;
        }

        minusBtn.addEventListener('click', function() {
            const value = parseInt(input.value) || min;
            if (value > min) {
                input.value = value - 1;
                input.dispatchEvent(new Event('change', { bubbles: true }));
            }
            updateButtons();
        });

        plusBtn.addEventListener('click', function() {
            const value = parseInt(input.value) || min;
            if (value < max) {
                input.value = value + 1;
                input.dispatchEvent(new Event('change', { bubbles: true }));
            }
            updateButtons();
        });

        input.addEventListener('change', function() {
            let value = parseInt(this.value) || min;
            if (value < min) value = min;
            if (value > max) value = max;
            this.value = value;
            updateButtons();
        });

        input.addEventListener('blur', function() {
            if (this.value === '' || parseInt(this.value) < min) {
                this.value = min;
            }
            updateButtons();
        });

        updateButtons();
    });
}

function initPasswordToggles() {
    document.querySelectorAll('.password-toggle').forEach(btn => {
        btn.addEventListener('click', function() {
            const input = this.closest('.password-wrapper').querySelector('.form-input');
            const icon = this.querySelector('svg');

            if (input.type === 'password') {
                input.type = 'text';
                icon.innerHTML = '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"></path><line x1="1" y1="1" x2="23" y2="23"></line>';
            } else {
                input.type = 'password';
                icon.innerHTML = '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path><circle cx="12" cy="12" r="3"></circle>';
            }
        });
    });
}

function initSidebarToggle() {
    const filterToggle = document.querySelector('.filter-toggle-btn');
    const sidebar = document.querySelector('.sidebar');

    if (filterToggle && sidebar) {
        filterToggle.addEventListener('click', function() {
            const isOpen = sidebar.classList.toggle('open');
            this.setAttribute('aria-expanded', isOpen);
        });
    }
}

function showToast(message, type = 'info') {
    const container = document.querySelector('.messages-container') || createToastContainer();
    const toast = document.createElement('div');
    toast.className = `message message-${type}`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <span class="message-text">${message}</span>
        <button class="message-close" aria-label="Dismiss">&times;</button>
    `;

    container.appendChild(toast);

    toast.querySelector('.message-close').addEventListener('click', function() {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    });

    setTimeout(() => {
        if (toast.parentNode) {
            toast.style.animation = 'slideIn 0.3s ease reverse';
            setTimeout(() => toast.remove(), 300);
        }
    }, 5000);
}

function createToastContainer() {
    const container = document.createElement('div');
    container.className = 'messages-container';
    container.setAttribute('aria-live', 'polite');
    document.body.appendChild(container);
    return container;
}

function formatCurrency(amount) {
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    }).format(amount);
}

function debounce(func, wait) {
    let timeout;
    return function(...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

function throttle(func, limit) {
    let inThrottle;
    return function(...args) {
        if (!inThrottle) {
            func.apply(this, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

window.ALVERON = {
    showToast,
    formatCurrency,
    debounce,
    throttle
};