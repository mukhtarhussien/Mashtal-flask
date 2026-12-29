(() => {
    const renderIcons = () => {
        if (window.lucide) window.lucide.createIcons();
    };

    const revealItems = document.querySelectorAll('.reveal');
    if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        const observer = new IntersectionObserver((entries, current) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('is-visible');
                    current.unobserve(entry.target);
                }
            });
        }, { threshold: 0.12 });
        revealItems.forEach(item => observer.observe(item));
    } else {
        revealItems.forEach(item => item.classList.add('is-visible'));
    }

    renderIcons();

    document.querySelectorAll('[data-image-preview]').forEach(form => {
        const input = form.querySelector('input[type="file"]');
        const preview = form.closest('.admin-product')?.querySelector('.admin-preview')
            || form.closest('.admin-create-form')?.querySelector('.admin-new-preview');
        if (!input || !preview) return;
        let currentUrl;
        input.addEventListener('change', () => {
            const file = input.files?.[0];
            if (!file) return;
            if (currentUrl) URL.revokeObjectURL(currentUrl);
            currentUrl = URL.createObjectURL(file);
            preview.src = currentUrl;
        });
    });
})();
