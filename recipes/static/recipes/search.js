const form = document.querySelector("#recipe-search");
const input = document.querySelector("#search-query");
const results = document.querySelector("#recipe-results");
const errorMessage = document.querySelector("#search-error");
let timer;
let activeRequest;

async function updateResults() {
  const request = new AbortController();
  activeRequest = request;
  const url = new URL(form.dataset.searchUrl, window.location.href);
  url.searchParams.set("q", input.value);
  try {
    const response = await fetch(url, { signal: request.signal });
    if (!response.ok) {
      throw new Error("Ошибка поиска");
    }
    const html = await response.text();
    if (!request.signal.aborted) {
      results.innerHTML = html;
      errorMessage.textContent = "";
    }
  } catch (error) {
    if (error.name !== "AbortError") {
      errorMessage.textContent = "Не удалось выполнить поиск.";
    }
  }
}

input.addEventListener("input", () => {
  clearTimeout(timer);
  activeRequest?.abort();
  timer = setTimeout(updateResults, 250);
});
