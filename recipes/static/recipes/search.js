const searchForm = document.querySelector("#recipe-search");
const searchInput = document.querySelector("#search-query");
const results = document.querySelector("#recipe-results");
const searchStatus = document.querySelector("#search-status");
let timer;
let pendingRequest;

async function updateResults() {
  const request = new AbortController();
  pendingRequest = request;
  const url = new URL(searchForm.dataset.searchUrl, window.location.origin);
  url.searchParams.set("q", searchInput.value);

  try {
    const response = await fetch(url, { signal: request.signal, cache: "no-store" });
    if (!response.ok) {
      throw new Error("Ошибка ответа сервера");
    }
    const html = await response.text();
    if (!request.signal.aborted) {
      results.innerHTML = html;
    }
  } catch (error) {
    if (!request.signal.aborted) {
      searchStatus.textContent = "Не удалось обновить результаты. Попробуйте повторить поиск.";
      searchStatus.hidden = false;
    }
  }
}

function scheduleSearch(delay) {
  clearTimeout(timer);
  pendingRequest?.abort();
  searchStatus.hidden = true;
  timer = setTimeout(updateResults, delay);
}

searchInput.addEventListener("input", () => scheduleSearch(250));
searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  scheduleSearch(0);
});
