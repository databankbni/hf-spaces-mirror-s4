// ======================================================
// GLOBAL CHARTS
// ======================================================

let forecastChart;
let pieChart;
let trendChart;

// ======================================================
// LOAD STATS
// ======================================================

async function loadStats() {

    try {

        const response =
            await fetch("/stats");

        const data =
            await response.json();

        document.getElementById(
            "totalCount"
        ).innerText = data.total;

        document.getElementById(
            "positifCount"
        ).innerText = data.positif;

        document.getElementById(
            "netralCount"
        ).innerText = data.netral;

        document.getElementById(
            "negatifCount"
        ).innerText = data.negatif;

        updatePieChart(data);

    } catch (error) {

        console.error(error);
    }
}

// ======================================================
// PREDICT SENTIMENT
// ======================================================

document
.getElementById("predictBtn")
.addEventListener(
    "click",
    predictSentiment
);

async function predictSentiment() {

    const text =
        document.getElementById(
            "textInput"
        ).value;

    if (!text.trim()) {

        alert(
            "Masukkan teks terlebih dahulu!"
        );

        return;
    }

    try {

        const response =
            await fetch("/predict", {

                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({
                    text: text
                })
            });

        const data =
            await response.json();

        showResult(data);

        loadStats();

        loadHistory();

    } catch (error) {

        console.error(error);

        alert(
            "Terjadi kesalahan"
        );
    }
}

// ======================================================
// SHOW RESULT
// ======================================================

function showResult(data) {

    const resultDiv =
        document.getElementById(
            "result"
        );

    let className = "";

    let emoji = "";

    if (
        data.sentiment === "Positif"
    ) {

        className =
            "result-positive";

        emoji = "😊";

    } else if (
        data.sentiment === "Netral"
    ) {

        className =
            "result-neutral";

        emoji = "😐";

    } else {

        className =
            "result-negative";

        emoji = "☹️";
    }

    resultDiv.innerHTML = `

    <div class="result-card ${className}">

        <h2>

            ${emoji}
            ${data.sentiment}

        </h2>

        <p>

            Confidence :
            ${data.confidence}%

        </p>

    </div>

    `;
}

// ======================================================
// LOAD HISTORY
// ======================================================

async function loadHistory() {

    try {

        const response =
            await fetch("/history");

        const history =
            await response.json();

        const tbody =
            document.getElementById(
                "historyBody"
            );

        tbody.innerHTML = "";

        history.forEach(item => {

            tbody.innerHTML += `

            <tr>

                <td>
                    ${item.time}
                </td>

                <td>
                    ${item.text}
                </td>

                <td>
                    ${item.sentiment}
                </td>

                <td>
                    ${item.confidence}%
                </td>

            </tr>

            `;
        });

    } catch (error) {

        console.error(error);
    }
}

// ======================================================
// LOAD MODEL INFO
// ======================================================

async function loadModelInfo() {

    try {

        const response =
            await fetch(
                "/model-info"
            );

        const data =
            await response.json();

        document.getElementById(
            "modelInfo"
        ).innerHTML = `

        <p>
            <strong>
            Model Sentimen :
            </strong>
            ${data.sentiment_model}
        </p>

        <p>
            <strong>
            Model Forecast :
            </strong>
            ${data.forecast_model}
        </p>

        <p>
            <strong>
            Kelas :
            </strong>
            ${data.classes.join(", ")}
        </p>

        <p>
            <strong>
            Horizon Forecast :
            </strong>
            ${data.forecast_horizon}
        </p>

        `;

    } catch (error) {

        console.error(error);
    }
}

// ======================================================
// LOAD FORECAST
// ======================================================

async function loadForecast() {

    try {

        const response =
            await fetch(
                "/forecast"
            );

        const data =
            await response.json();

        console.log(
            "FORECAST DATA:",
            data
        );

        if(data.error){

            console.error(
                data.error
            );

            return;
        }

        createForecastChart(
            data
        );

        createTrendChart(
            data
        );

    }

    catch(error){

        console.error(
            error
        );
    }
}

// ======================================================
// FORECAST CHART
// ======================================================

function createForecastChart(data) {

    if (forecastChart) {

        forecastChart.destroy();
    }

    const options = {

        chart: {

            type: "line",

            height: 450,

            toolbar: {

                show: true
            }
        },

        series: [

            {
                name: "Positif",
                data: data.positif
            },

            {
                name: "Netral",
                data: data.netral
            },

            {
                name: "Negatif",
                data: data.negatif
            }

        ],

        xaxis: {

            categories: data.bulan
        },

        stroke: {

            curve: "smooth",

            width: 4
        },

        markers: {

            size: 5
        },

        dataLabels: {

            enabled: false
        },

        legend: {

            position: "top"
        },

        theme: {

            mode: "dark"
        }
    };

    forecastChart = new ApexCharts(

        document.querySelector(
            "#forecastChart"
        ),

        options

    );

    forecastChart.render();
}

// ======================================================
// PIE CHART
// ======================================================

function updatePieChart(stats) {

    if (pieChart) {

        pieChart.destroy();
    }

    const options = {

        chart: {

            type: "donut",

            height: 400
        },

        labels: [

            "Positif",

            "Netral",

            "Negatif"
        ],

        series: [

            stats.positif,

            stats.netral,

            stats.negatif
        ],

        theme: {

            mode: "dark"
        }
    };

    pieChart =
        new ApexCharts(
            document.querySelector(
                "#pieChart"
            ),
            options
        );

    pieChart.render();
}

// ======================================================
// TREND CHART
// ======================================================

function createTrendChart(data) {

    if (trendChart) {

        trendChart.destroy();
    }

    const options = {

        chart: {

            type: "area",

            height: 400
        },

        series: [

            {
                name: "Positif",
                data: data.positif
            },

            {
                name: "Netral",
                data: data.netral
            },

            {
                name: "Negatif",
                data: data.negatif
            }

        ],

        xaxis: {

            categories: data.bulan
        },

        stroke: {

            curve: "smooth"
        },

        dataLabels: {

            enabled: false
        },

        theme: {

            mode: "dark"
        }
    };

    trendChart = new ApexCharts(

        document.querySelector(
            "#trendChart"
        ),

        options

    );

    trendChart.render();
}

// ======================================================
// INIT
// ======================================================

document.addEventListener(
    "DOMContentLoaded",
    function () {

        loadStats();

        loadHistory();

        loadForecast();

        loadModelInfo();
    }
);