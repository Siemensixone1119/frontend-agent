// Получаем элементы DOM
const countDisplay = document.getElementById('count-display');
const addBtn = document.getElementById('add-btn');
const resetBtn = document.getElementById('reset-btn');

// Текущее значение счетчика
let pageCount = 0;

// Функция обновления отображения
function updateDisplay() {
    countDisplay.textContent = pageCount;
}

// Обработчик кнопки "Добавить"
addBtn.addEventListener('click', () => {
    pageCount++;
    updateDisplay();
});

// Обработчик кнопки "Сбросить"
resetBtn.addEventListener('click', () => {
    pageCount = 0;
    updateDisplay();
});

// Инициализация при загрузке
updateDisplay();