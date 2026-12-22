// Type (Expense/Income) change hone pe sirf matching category group dikhata hai.
document.addEventListener("DOMContentLoaded", () => {
    const typeSelect = document.getElementById("type");
    const categorySelect = document.getElementById("category_id");

    if (!typeSelect || !categorySelect) {
        return;
    }

    function syncCategories() {
        const selectedType = typeSelect.value;

        categorySelect.querySelectorAll("optgroup").forEach((group) => {
            const matches = group.label.toLowerCase() === selectedType;
            group.hidden = !matches;
            group.disabled = !matches;
        });

        // Agar current selection disabled group mein hai, toh pehla valid option select karo
        const current = categorySelect.selectedOptions[0];
        if (!current || current.parentElement.disabled) {
            const firstEnabled = categorySelect.querySelector("optgroup:not([disabled]) option");
            if (firstEnabled) {
                categorySelect.value = firstEnabled.value;
            }
        }
    }

    typeSelect.addEventListener("change", syncCategories);
    syncCategories();
});