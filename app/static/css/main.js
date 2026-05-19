function confirmDelete() {
    return confirm("Переместить продукт в корзину?");
}

function confirmDeleteExpired() {
    return confirm("Переместить все просроченные продукты в корзину?");
}

function confirmPermanentDelete() {
    return confirm("Удалить продукт навсегда?");
}

function confirmClearTrash() {
    return confirm("Очистить корзину полностью?");
}

document.addEventListener("DOMContentLoaded", function () {
    const bars = document.querySelectorAll(".analytics-bar");

    bars.forEach(function (bar) {
        const width = Number(bar.dataset.width || 0);
        bar.style.width = width + "%";
    });
});