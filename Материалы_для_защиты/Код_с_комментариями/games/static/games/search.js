// Находим форму, поле ввода, блок карточек и сообщение об ошибке по ID из catalog.html.
const searchForm = document.querySelector("#game-search");
const searchInput = document.querySelector("#search-query");
const results = document.querySelector("#game-results");
const searchStatus = document.querySelector("#search-status");
// timer хранит задержку ввода, pendingRequest позволяет отменить предыдущий запрос.
let timer;
let pendingRequest;

// Запрашиваем у Django HTML карточек. Браузер остаётся на главной странице.
async function updateResults() {
  const request = new AbortController();
  pendingRequest = request;
  // Адрес берём из data-search-url, а searchParams кодирует введённый текст как параметр q.
  const url = new URL(searchForm.dataset.searchUrl, window.location.origin);
  url.searchParams.set("q", searchInput.value);

  try {
    // await ждёт ответ. signal позволяет остановить запрос, если пользователь уже поменял строку.
    const response = await fetch(url, { signal: request.signal, cache: "no-store" });
    if (!response.ok) {
      throw new Error("Ошибка ответа сервера");
    }
    const html = await response.text();
    // Обновляем список лишь тогда, когда ответ относится к ещё активному запросу.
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

// Сбрасываем прошлый таймер и запрос. Новый запуск произойдёт через указанную задержку.
function scheduleSearch(delay) {
  clearTimeout(timer);
  pendingRequest?.abort();
  searchStatus.hidden = true;
  timer = setTimeout(updateResults, delay);
}

// При наборе ждём 250 мс, а при отправке формы запускаем поиск сразу и отменяем полную навигацию.
searchInput.addEventListener("input", () => scheduleSearch(250));
searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  scheduleSearch(0);
});
