document.addEventListener('DOMContentLoaded', function() {
    initWishlistButtons();
    initWishlistPage();
});

function initWishlistButtons() {
    document.addEventListener('click', function(e) {
        const wishlistBtn = e.target.closest('[data-wishlist]');
        if (!wishlistBtn) return;

        e.preventDefault();
        const productId = wishlistBtn.dataset.wishlist;
        if (productId) {
            toggleWishlist(productId, wishlistBtn);
        }
    });
}

async function toggleWishlist(productId, button) {
    const isActive = button.classList.contains('active') || button.dataset.wishlisted === 'true';
    const originalContent = button.innerHTML;
    const originalDisabled = button.disabled;

    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span>';

    try {
        const response = await fetch(`${isActive ? '/wishlist/remove/' : '/wishlist/add/'}${productId}/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest'
            }
        });

        const data = await response.json();

        if (data.success) {
            if (isActive) {
                button.classList.remove('active');
                button.dataset.wishlisted = 'false';
                button.setAttribute('aria-label', 'Add to wishlist');
                ALVERON.showToast('Removed from wishlist', 'success');

                if (button.closest('.wishlist-item')) {
                    const item = button.closest('.wishlist-item');
                    item.style.animation = 'fadeOut 0.3s ease forwards';
                    setTimeout(() => {
                        item.remove();
                        checkEmptyWishlist();
                    }, 300);
                }
            } else {
                button.classList.add('active');
                button.dataset.wishlisted = 'true';
                button.setAttribute('aria-label', 'Remove from wishlist');
                ALVERON.showToast('Added to wishlist', 'success');
            }
            updateWishlistCount(data.wishlist_count);
        } else if (data.redirect) {
            window.location.href = data.redirect;
        } else {
            ALVERON.showToast(data.error || 'Failed to update wishlist', 'error');
        }
    } catch (error) {
        ALVERON.showToast('An error occurred. Please try again.', 'error');
    } finally {
        button.disabled = originalDisabled;
        if (!isActive) {
            button.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
                </svg>
            `;
        } else {
            button.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                    <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
                </svg>
            `;
        }
    }
}

function initWishlistPage() {
    const wishlistContainer = document.querySelector('.wishlist-grid');
    if (!wishlistContainer) return;

    const moveToCartButtons = wishlistContainer.querySelectorAll('[data-move-to-cart]');
    moveToCartButtons.forEach(btn => {
        btn.addEventListener('click', async function(e) {
            e.preventDefault();
            const productId = this.dataset.moveToCart;
            if (!productId) return;

            const originalContent = this.innerHTML;
            this.disabled = true;
            this.innerHTML = '<span class="spinner"></span>';

            try {
                const response = await fetch(`/cart/add/${productId}/`, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': getCsrfToken(),
                        'X-Requested-With': 'XMLHttpRequest'
                    }
                });

                const data = await response.json();

                if (data.success) {
                    ALVERON.showToast('Moved to cart', 'success');
                    updateCartCount(data.cart_count);

                    const wishlistItem = this.closest('.wishlist-item');
                    if (wishlistItem) {
                        wishlistItem.style.animation = 'fadeOut 0.3s ease forwards';
                        setTimeout(() => {
                            wishlistItem.remove();
                            checkEmptyWishlist();
                        }, 300);
                    }
                } else {
                    ALVERON.showToast(data.error || 'Failed to move to cart', 'error');
                }
            } catch (error) {
                ALVERON.showToast('An error occurred. Please try again.', 'error');
            } finally {
                this.disabled = false;
                this.innerHTML = originalContent;
            }
        });
    });
}

function checkEmptyWishlist() {
    const wishlistContainer = document.querySelector('.wishlist-grid');
    if (wishlistContainer && wishlistContainer.children.length === 0) {
        wishlistContainer.innerHTML = `
            <div class="empty-wishlist" style="grid-column: 1 / -1; text-align: center; padding: var(--spacing-4xl) var(--container-padding);">
                <svg class="empty-wishlist-icon" width="100" height="100" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="margin: 0 auto var(--spacing-xl); color: var(--muted-color);">
                    <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path>
                </svg>
                <h2 class="empty-wishlist-title" style="font-size: var(--fs-2xl); margin-bottom: var(--spacing-sm);">Your Wishlist is Empty</h2>
                <p class="empty-wishlist-description" style="font-size: var(--fs-base); color: var(--text-muted); margin-bottom: var(--spacing-xl);">Save items you love for later.</p>
                <a href="{% url 'product_list' %}" class="btn btn-primary btn-lg">Explore Products</a>
            </div>
        `;
    }
}

function updateWishlistCount(count) {
    const wishlistBadge = document.querySelector('.wishlist-btn .icon-badge');
    if (wishlistBadge) {
        if (count > 0) {
            wishlistBadge.textContent = count;
            wishlistBadge.style.display = 'flex';
        } else {
            wishlistBadge.style.display = 'none';
        }
    }
}

function updateCartCount(count) {
    const cartBadge = document.querySelector('.cart-btn .icon-badge');
    if (cartBadge) {
        if (count > 0) {
            cartBadge.textContent = count;
            cartBadge.style.display = 'flex';
        } else {
            cartBadge.style.display = 'none';
        }
    }
}

function getCsrfToken() {
    const token = document.querySelector('[name=csrfmiddlewaretoken]');
    return token ? token.value : '';
}

const style = document.createElement('style');
style.textContent = `
    @keyframes fadeOut {
        from { opacity: 1; transform: translateX(0); }
        to { opacity: 0; transform: translateX(-20px); }
    }

    [data-wishlist].active {
        color: var(--error-color) !important;
    }

    [data-wishlist].active svg {
        fill: currentColor !important;
    }
`;
document.head.appendChild(style);