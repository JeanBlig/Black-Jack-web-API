
function renderCards(containerId, cards) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";
    cards.forEach(c => {
        let img = document.createElement("img");
        img.src = "/static/images/" + c.file;
        img.width = 100;
        container.appendChild(img);
    });
}

async function startGame() {
    showResult(""); // Clear previous result
    const bet = document.getElementById("bet").value || 0;

    let res = await fetch("/start", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({bet: bet})
    });

    let data = await res.json();
    renderCards("player", data.player.cards);
    renderCards("dealer", data.dealer.cards);
    document.getElementById("chips").innerText = "Chips: " + data.chips.total;
}

function showResult(message) {
    document.getElementById("result").innerText = message || "";
}

async function hit() {
    let res = await fetch("/hit", {method: "POST"});
    let data = await res.json();
    renderCards("player", data.player.cards);
    document.getElementById("chips").innerText = "Chips: " + data.chips.total;
    if (data.result) showResult(data.result);
}


async function stand() {
    let res = await fetch("/stand", {method: "POST"});
    let data = await res.json();
    renderCards("dealer", data.dealer.cards);
    document.getElementById("chips").innerText = "Chips: " + data.chips.total;
    if (data.result) showResult(data.result);
}
