import io
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.models import Terminal

SITE_DIR = os.path.dirname(os.path.abspath(__file__))
CHARTS_FILE = os.path.join(SITE_DIR, "charts.json")


def load_charts():  # читаем список графиков из json
    if not os.path.exists(CHARTS_FILE):
        return []
    with open(CHARTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_charts(charts):  # сохраняем список графиков в json
    with open(CHARTS_FILE, "w", encoding="utf-8") as f:
        json.dump(charts, f, ensure_ascii=False, indent=2)


def add_chart(chart):  # добавляем новый график
    charts = load_charts()
    charts.append(chart)
    save_charts(charts)


def delete_chart(index):  # удаляем график по номеру
    charts = load_charts()
    if 0 <= index < len(charts):
        charts.pop(index)
        save_charts(charts)


def draw_chart(chart, db):  # рисуем график и возвращаем картинку png
    terminals = db.query(Terminal).all()
    col = chart.get("group_col", "city")
    metric = chart.get("metric_type", "count")
    groups = {}
    for t in terminals:
        key = str(getattr(t, col, "Другое"))
        if key not in groups:
            groups[key] = []
        groups[key].append(t)
    labels = list(groups.keys())
    values = []
    for key in labels:
        items = groups[key]
        if metric == "sum_turnover":
            values.append(round(sum(t.daily_tx_amount_rub for t in items), 2))
        elif metric == "avg_temp":
            values.append(round(sum(t.cpu_temp_c for t in items) / len(items), 1))
        elif metric == "sum_errors":
            values.append(sum(t.reader_errors_count for t in items))
        else:
            values.append(len(items))
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    chart_type = chart.get("chart_type", "bar")
    palette = ["#2563eb", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#ec4899"]
    colors = [palette[i % len(palette)] for i in range(len(labels))]
    if chart_type == "pie":
        ax.pie(values, labels=labels, autopct="%1.1f%%", colors=colors)
    elif chart_type == "cluster":
        for i, key in enumerate(labels):
            items = groups[key]
            xs = [t.cpu_temp_c for t in items]
            if metric == "sum_turnover":
                ys = [t.daily_tx_amount_rub for t in items]
                default_y = "Дневной оборот, руб."
            else:
                ys = [t.reader_errors_count for t in items]
                default_y = "Ошибки ридера, шт."
            ax.scatter(xs, ys, label=key, color=colors[i], alpha=0.8)
        ax.set_xlabel(chart.get("x_label") or "Температура CPU, °C")
        ax.set_ylabel(chart.get("y_label") or default_y)
        ax.legend(fontsize=8)
        ax.grid(True, linestyle="--", alpha=0.4)
    elif chart_type == "barh":
        ax.barh(labels, values, color=colors)
        ax.set_xlabel(chart.get("x_label", ""))
        ax.set_ylabel(chart.get("y_label", ""))
        ax.grid(axis="x", linestyle="--", alpha=0.4)
    else:
        ax.bar(labels, values, color=colors)
        ax.set_xlabel(chart.get("x_label", ""))
        ax.set_ylabel(chart.get("y_label", ""))
        ax.tick_params(axis="x", rotation=15)
        ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_title(chart.get("title", "График"), fontsize=12, fontweight="bold")
    plt.tight_layout()
    image = io.BytesIO()
    fig.savefig(image, format="png", dpi=110)
    plt.close(fig)
    image.seek(0)
    return image.getvalue()