const PALETTE = [
    "#2563eb", "#dc2626", "#16a34a", "#f59e0b", "#8b5cf6",
    "#0891b2", "#db2777", "#65a30d", "#64748b",
];
const INCOME_COLOR = "#16a34a";
const EXPENSE_COLOR = "#dc2626";

function formatINR(value) {
    return "₹" + Number(value).toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    });
}

// Chart ki jagah text message. textContent use kiya (innerHTML nahi), taaki injection na ho.
function showMessage(canvas, text) {
    const message = document.createElement("p");
    message.className = "text-muted mb-0";
    message.textContent = text;
    canvas.replaceWith(message);
}

function hasData(values) {
    return values.some((value) => value > 0);
}

const moneyAxis = {
    beginAtZero: true,
    ticks: { callback: (value) => "₹" + value.toLocaleString("en-US") },
};

const moneyTooltip = {
    callbacks: {
        label: (context) => `${context.dataset.label}: ${formatINR(context.parsed.y)}`,
    },
};

function renderMonthly(canvas, data) {
    if (!hasData(data.income) && !hasData(data.expense)) {
        showMessage(canvas, "No income or expense data for these months.");
        return;
    }
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: data.labels,
            datasets: [
                { label: "Income", data: data.income, backgroundColor: INCOME_COLOR },
                { label: "Expense", data: data.expense, backgroundColor: EXPENSE_COLOR },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: moneyAxis },
            plugins: { tooltip: moneyTooltip },
        },
    });
}

function renderCategories(canvas, data) {
    if (data.labels.length === 0) {
        showMessage(canvas, "No expenses to show for this period.");
        return;
    }
    new Chart(canvas, {
        type: "doughnut",
        data: {
            labels: data.labels,
            datasets: [{
                data: data.values,
                backgroundColor: data.labels.map((_, index) => PALETTE[index % PALETTE.length]),
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: "bottom" },
                tooltip: {
                    callbacks: {
                        label: (context) => `${context.label}: ${formatINR(context.parsed)}`,
                    },
                },
            },
        },
    });
}

function renderDaily(canvas, data) {
    if (!hasData(data.values)) {
        showMessage(canvas, `No expenses recorded in ${data.month_label}.`);
        return;
    }
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: data.labels,
            datasets: [{ label: "Expense", data: data.values, backgroundColor: EXPENSE_COLOR }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: moneyAxis,
                x: { title: { display: true, text: `Day of ${data.month_label}` } },
            },
            plugins: { legend: { display: false }, tooltip: moneyTooltip },
        },
    });
}

// data-chart attribute ki value se renderer chunte hain
const RENDERERS = {
    monthly: renderMonthly,
    categories: renderCategories,
    daily: renderDaily,
};

async function loadChart(canvas) {
    const render = RENDERERS[canvas.dataset.chart];
    if (!render) {
        return;
    }
    try {
        const response = await fetch(canvas.dataset.url);
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        render(canvas, await response.json());
    } catch (error) {
        console.error("Chart load failed:", error);
        showMessage(canvas, "Could not load chart data.");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("canvas[data-chart]").forEach(loadChart);
});