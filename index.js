// Хиты продаж (первые 8 товаров)
function renderHits() {
    const grid = document.getElementById('hitsGrid');
    console.log('renderHits вызван, grid:', grid);
    console.log('products:', products);
    
    if (grid) {
        // Берём первые 8 товаров для хитов
        const hitsProducts = products.slice(0, 8);
        console.log('hitsProducts:', hitsProducts);
        
        grid.innerHTML = hitsProducts.map(p => renderProductCard(p)).join('');
        console.log('grid.innerHTML установлен');
        
        attachProductEvents();
    } else {
        console.error('Элемент hitsGrid не найден!');
    }
}

function setupIndexEvents() {
    const appBtn = document.getElementById('appBtn');
    if (appBtn) {
        appBtn.addEventListener('click', () => {
            alert('Скачивайте мобильное приложение "Четыре Лапы" в App Store и Google Play!');
        });
    }

    document.querySelectorAll('.offer-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const offer = btn.dataset.offer;
            if (offer === 'cosmic') {
                alert('🌌 Космические скидки до 30% на корма Purina, Royal Canin, Whiskas! Действует до 12 апреля');
            } else if (offer === 'parasite') {
                alert('🛡️ Защита от паразитов со скидкой 35% на Advantage, Frontline, Milbemax! + двойные Пет-ковины');
            } else if (offer === 'gift') {
                alert('🎁 Подарочные карты от 500 до 5000 ₽. Отличный подарок для владельцев питомцев!');
            }
        });
    });

    const subscribeBtn = document.getElementById('subscribeBtn');
    const subscribeEmail = document.getElementById('subscribeEmail');
    if (subscribeBtn) {
        subscribeBtn.addEventListener('click', () => {
            const email = subscribeEmail.value.trim();
            if (email && email.includes('@') && email.includes('.')) {
                alert(`🎉 Спасибо за подписку, ${email}! Вы будете получать лучшие предложения.`);
                subscribeEmail.value = '';
            } else {
                alert('Пожалуйста, введите корректный email');
            }
        });
    }

    const globalSearch = document.getElementById('globalSearch');
    if (globalSearch) {
        globalSearch.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                const query = globalSearch.value.trim();
                if (query) {
                    localStorage.setItem('searchQuery', query);
                    window.location.href = '../catalog/catalog.html';
                }
            }
        });
    }
}

// Загружаем сохранённые картинки и рендерим
document.addEventListener('DOMContentLoaded', () => {
    console.log('DOM загружен');
    loadProductImages();
    renderHits();
    setupIndexEvents();
    updateCounters();
});