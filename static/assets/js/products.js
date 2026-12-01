function toggleCompare(button) {
    const card = button.closest(".product-card");
    if (!card) return;
    const panel = card.querySelector(".compare-panel");
    if (!panel) return;

    const isOpen = panel.classList.toggle("open");
    button.textContent = isOpen ? "Hide Comparison" : "Compare Prices";
}
