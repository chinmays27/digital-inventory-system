/* ==========================================================================
   Digital Inventory & Sales Management System - Frontend JS
   ========================================================================== */

document.addEventListener("DOMContentLoaded", function () {
    // Mobile sidebar toggle
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const sidebar = document.getElementById("appSidebar");
    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener("click", function () {
            sidebar.classList.toggle("show");
        });
    }

    // Render Dashboard Charts if chart data exists on the page
    const chartDataEl = document.getElementById("dashboardChartData");
    if (chartDataEl && typeof Chart !== "undefined") {
        const payload = JSON.parse(chartDataEl.textContent);
        const currency = chartDataEl.dataset.currency || "₹";

        // 1. Last 7 Days Sales Bar Chart
        const salesCanvas = document.getElementById("salesTrendChart");
        if (salesCanvas && payload.sales_7_days) {
            new Chart(salesCanvas, {
                type: "bar",
                data: {
                    labels: payload.sales_7_days.labels,
                    datasets: [{
                        label: `Daily Sales (${currency})`,
                        data: payload.sales_7_days.values,
                        backgroundColor: "rgba(30, 64, 175, 0.8)",
                        borderColor: "#1e40af",
                        borderWidth: 1,
                        borderRadius: 6
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: function (value) {
                                    return currency + value;
                                }
                            }
                        }
                    }
                }
            });
        }

        // 2. Stock by Category Doughnut Chart
        const stockCanvas = document.getElementById("categoryStockChart");
        if (stockCanvas && payload.stock_by_category) {
            new Chart(stockCanvas, {
                type: "doughnut",
                data: {
                    labels: payload.stock_by_category.labels,
                    datasets: [{
                        data: payload.stock_by_category.values,
                        backgroundColor: [
                            "#2563eb",
                            "#10b981",
                            "#f59e0b",
                            "#8b5cf6",
                            "#ef4444",
                            "#06b6d4"
                        ],
                        borderWidth: 2,
                        borderColor: "#ffffff"
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: "bottom"
                        }
                    }
                }
            });
        }
    }
});