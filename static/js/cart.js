document.addEventListener('DOMContentLoaded', function() {
    initCartPage();
    initAddToCartButtons();
});

function initCartPage() {
    const cartItemsContainer = document.querySelector('.cart-items');
    if (!cartItemsContainer) return;

    const quantityForms = cartItemsContainer.querySelectorAll('.quantity-form');
    quantityForms.forEach(form => {
        const input = form.querySelector('.qty-input');
        if (!input) return;

        let debounceTimer;
        input.addEventListener('change', function() {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                updateCartQuantity(this);
            }, 300);
        });
    });
}

function initAddToCartButtons() {
    document.addEventListener('click', function(e) {
        const addToCartBtn = e.target.closest('[data-add-to-cart]');
        if (!addToCartBtn) return;

        e.preventDefault();
        const productId = addToCartBtn.dataset.addToCart;
        if (productId) {
            addToCart(productId, addToCartBtn);
        }
    });
}

async function addToCart(productId, button) {
    const originalContent = button.innerHTML;
    const originalDisabled = button.disabled;

    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span> Adding...';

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
            ALVERON.showToast('Added to cart', 'success');
            updateCartCount(data.cart_count);
            updateWishlistCount(data.wishlist_count);

            if (button.classList.contains('product-card')) {
                button.classList.add('added');
                setTimeout(() => button.classList.remove('added'), 2000);
            }
        } else {
            ALVERON.showToast(data.error || 'Failed to add to cart', 'error');
        }
    } catch (error) {
        ALVERON.showToast('An error occurred. Please try again.', 'error');
    } finally {
        button.disabled = originalDisabled;
        button.innerHTML = originalContent;
    }
}

async function updateCartQuantity(input) {
    const form = input.closest('.quantity-form');
    const itemId = form.dataset.itemId;
    const quantity = parseInt(input.value) || 1;

    if (!itemId) return;

    const originalValue = input.value;

    try {
        const response = await fetch(`/cart/update/${itemId}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify({ quantity })
        });

        const data = await response.json();

        if (data.success) {
            updateCartTotals(data);
            ALVERON.showToast('Cart updated', 'success');
        } else {
            ALVERON.showToast(data.error || 'Failed to update cart', 'error');
            input.value = originalValue;
        }
    } catch (error) {
        ALVERON.showToast('An error occurred. Please try again.', 'error');
        input.value = originalValue;
    }
}

async function removeFromCart(itemId, button) {
    const originalContent = button.innerHTML;
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span>';

    try {
        const response = await fetch(`/cart/remove/${itemId}/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest'
            }
        });

        const data = await response.json();

        if (data.success) {
            const cartItem = button.closest('.cart-item');
            if (cartItem) {
                cartItem.style.animation = 'fadeOut 0.3s ease forwards';
                setTimeout(() => {
                    cartItem.remove();
                    checkEmptyCart();
                }, 300);
            }
            updateCartTotals(data);
            updateCartCount(data.cart_count);
            ALVERON.showToast('Item removed', 'success');
        } else {
            ALVERON.showToast(data.error || 'Failed to remove item', 'error');
        }
    } catch (error) {
        ALVERON.showToast('An error occurred. Please try again.', 'error');
    } finally {
        button.disabled = false;
        button.innerHTML = originalContent;
    }
}

function updateCartTotals(data) {
    const subtotalEl = document.querySelector('.summary-row:not(.total) .value');
    const totalEl = document.querySelector('.summary-row.total .value');

    if (subtotalEl && data.subtotal !== undefined) {
        subtotalEl.textContent = ALVERON.formatCurrency(data.subtotal);
    }
    if (totalEl && data.total !== undefined) {
        totalEl.textContent = ALVERON.formatCurrency(data.total);
    }

    const shippingEl = document.querySelector('.summary-row:nth-child(2) .value');
    if (shippingEl && data.shipping !== undefined) {
        shippingEl.textContent = data.shipping === 0 ? 'Free' : ALVERON.formatCurrency(data.shipping);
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

function checkEmptyCart() {
    const cartItemsContainer = document.querySelector('.cart-items');
    if (cartItemsContainer && cartItemsContainer.children.length === 0) {
        cartItemsContainer.innerHTML = `
            <div class="cart-empty">
                <svg class="cart-empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
                    <circle cx="9" cy="21" r="1"></circle>
                    <circle cx="20" cy="21" r="1"></circle>
                    <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"></path>
                </svg>
                <h2 class="cart-empty-title">Your Cart is Empty</h2>
                <p class="cart-empty-description">Looks like you haven't added any items yet.</p>
                <a href="{% url 'home' %}" class="btn btn-primary btn-lg">
                    Start Shopping
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                        <line x1="5" y1="12" x2="19" y2="12"></line>
                        <polyline points="12 5 19 12 12 19"></polyline>
                    </svg>
                </a>
            </div>
        `;

        const cartSummary = document.querySelector('.cart-summary');
        if (cartSummary) {
            cartSummary.style.display = 'none';
        }
    }
}

function getCsrfToken() {
    const token = document.querySelector('[name=csrfmiddlewaretoken]');
    return token ? token.value : '';
}

document.addEventListener('click', function(e) {
    const removeBtn = e.target.closest('[data-remove-from-cart]');
    if (removeBtn) {
        e.preventDefault();
        const itemId = removeBtn.dataset.removeFromCart;
        if (itemId) {
            removeFromCart(itemId, removeBtn);
        }
    }
});

const style = document.createElement('style');
style.textContent = `
    @keyframes fadeOut {
        from { opacity: 1; transform: translateX(0); }
        to { opacity: 0; transform: translateX(-20px); }
    }
`;
document.head.appendChild(style);