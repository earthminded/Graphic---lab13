import math
import tkinter as tk
from tkinter import messagebox


def cross_z(p1, p2, p):
    return (p2[0] - p1[0]) * (p[1] - p1[1]) - (p2[1] - p1[1]) * (p[0] - p1[0])


def polygon_signed_area(poly):
    area = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += (x1 * y2 - x2 * y1)
    return area * 0.5


def is_convex(poly):
    n = len(poly)
    if n < 3:
        return False
    sign = 0
    for i in range(n):
        c = cross_z(poly[i], poly[(i + 1) % n], poly[(i + 2) % n])
        if abs(c) > 1e-6:
            cur_sign = 1 if c > 0 else -1
            if sign == 0:
                sign = cur_sign
            elif sign != cur_sign:
                return False
    return sign != 0


def line_intersection(s, e, cp1, cp2):
    dc = (cp1[0] - cp2[0], cp1[1] - cp2[1])
    dp = (s[0] - e[0], s[1] - e[1])
    n1 = cp1[0] * cp2[1] - cp1[1] * cp2[0]
    n2 = s[0] * e[1] - s[1] * e[0]
    denom = dc[0] * dp[1] - dc[1] * dp[0]
    if abs(denom) < 1e-9:
        return s
    x = (n1 * dp[0] - n2 * dc[0]) / denom
    y = (n1 * dp[1] - n2 * dc[1]) / denom
    return (x, y)


def sutherland_hodgman_clip(subject_poly, clip_poly):
    if len(subject_poly) < 3 or len(clip_poly) < 3:
        return []

    orientation = 1.0 if polygon_signed_area(clip_poly) > 0 else -1.0
    output_list = list(subject_poly)

    for i in range(len(clip_poly)):
        cp1 = clip_poly[i]
        cp2 = clip_poly[(i + 1) % len(clip_poly)]
        input_list = output_list
        output_list = []
        if not input_list:
            break

        s = input_list[-1]
        for e in input_list:
            e_inside = cross_z(cp1, cp2, e) * orientation >= -1e-6
            s_inside = cross_z(cp1, cp2, s) * orientation >= -1e-6

            if e_inside:
                if not s_inside:
                    output_list.append(line_intersection(s, e, cp1, cp2))
                output_list.append(e)
            elif s_inside:
                output_list.append(line_intersection(s, e, cp1, cp2))
            s = e

    return output_list


def scanline_fill_intervals(poly, step=2):
    if len(poly) < 3:
        return []
    ys = [p[1] for p in poly]
    y_min = int(math.ceil(min(ys)))
    y_max = int(math.floor(max(ys)))

    intervals = []
    n = len(poly)
    for y in range(y_min, y_max + 1, step):
        xs = []
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if abs(y1 - y2) < 1e-6:
                continue
            ymin_edge = min(y1, y2)
            ymax_edge = max(y1, y2)
            if ymin_edge <= y < ymax_edge:
                xk = x1 + (x2 - x1) * (y - y1) / (y2 - y1)
                xs.append(xk)
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            intervals.append((xs[k], y, xs[k + 1], y))
    return intervals


class PolygonClipFillApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Лабораторная работа №13 - Отсечение и закрашивание многоугольников")
        self.root.geometry("1120x680")

        self.subject_pts = []
        self.window_pts = []
        self.clipped_pts = []
        self.drag_target = None

        self.edit_mode = tk.StringVar(value="subject")
        self.fill_color = tk.StringVar(value="#4ade80")

        top = tk.Frame(root, padx=8, pady=6)
        top.pack(side=tk.TOP, fill=tk.X)

        f_mode = tk.LabelFrame(top, text="Режим задания вершин", padx=6, pady=4)
        f_mode.pack(side=tk.LEFT, padx=4)
        tk.Radiobutton(f_mode, text="Многоугольник (красный)", variable=self.edit_mode, value="subject").pack(side=tk.LEFT, padx=4)
        tk.Radiobutton(f_mode, text="Окно отсечения (синее)", variable=self.edit_mode, value="window").pack(side=tk.LEFT, padx=4)

        f_color = tk.LabelFrame(top, text="Цвет заливки", padx=6, pady=4)
        f_color.pack(side=tk.LEFT, padx=4)
        colors = [("Зеленый", "#4ade80"), ("Голубой", "#38bdf8"), ("Желтый", "#facc15"), ("Оранжевый", "#fb923c")]
        for cname, ccode in colors:
            tk.Radiobutton(f_color, text=cname, variable=self.fill_color, value=ccode, command=self.redraw).pack(side=tk.LEFT, padx=3)

        f_act = tk.LabelFrame(top, text="Действия", padx=6, pady=4)
        f_act.pack(side=tk.LEFT, padx=4)
        tk.Button(f_act, text="Выполнить отсечение и заливку", bg="#bbf7d0", command=self.run_clip).pack(side=tk.LEFT, padx=3)
        tk.Button(f_act, text="Пример", bg="#fef08a", command=self.load_example).pack(side=tk.LEFT, padx=3)
        tk.Button(f_act, text="Очистить всё", bg="#fecaca", command=self.clear_all).pack(side=tk.LEFT, padx=3)

        self.status_lbl = tk.Label(root, text="ЛКМ - добавить/перетащить вершину | ПКМ - удалить вершину", anchor="w", padx=10)
        self.status_lbl.pack(side=tk.BOTTOM, fill=tk.X, pady=4)

        self.canvas = tk.Canvas(root, bg="white", highlightthickness=1, highlightbackground="#cbd5e1")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self.canvas.bind("<Configure>", lambda _: self.redraw())
        self.canvas.bind("<Button-1>", self.on_left_down)
        self.canvas.bind("<B1-Motion>", self.on_left_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_left_up)
        self.canvas.bind("<Button-3>", self.on_right_click)

        self.load_example()

    def load_example(self):
        self.window_pts = [(220.0, 150.0), (680.0, 130.0), (630.0, 480.0), (170.0, 460.0)]
        self.subject_pts = [(150.0, 210.0), (360.0, 100.0), (540.0, 190.0), (490.0, 390.0), (310.0, 430.0), (180.0, 320.0)]
        self.clipped_pts = []
        self.status_lbl.config(text="Загружен пример. Нажмите «Выполнить отсечение и заливку».")
        self.redraw()

    def clear_all(self):
        self.subject_pts.clear()
        self.window_pts.clear()
        self.clipped_pts.clear()
        self.status_lbl.config(text="Поле очищено. Задайте вершины окна и многоугольника кликами ЛКМ.")
        self.redraw()

    def find_near_vertex(self, x, y, radius=9):
        for i, (vx, vy) in enumerate(self.subject_pts):
            if math.hypot(x - vx, y - vy) <= radius:
                return ("subject", i)
        for i, (vx, vy) in enumerate(self.window_pts):
            if math.hypot(x - vx, y - vy) <= radius:
                return ("window", i)
        return None

    def on_left_down(self, event):
        hit = self.find_near_vertex(event.x, event.y)
        if hit is not None:
            self.drag_target = hit
            return
        if self.edit_mode.get() == "subject":
            self.subject_pts.append((float(event.x), float(event.y)))
        else:
            self.window_pts.append((float(event.x), float(event.y)))
        self.clipped_pts = []
        self.redraw()

    def on_left_drag(self, event):
        if self.drag_target is None:
            return
        kind, idx = self.drag_target
        if kind == "subject":
            self.subject_pts[idx] = (float(event.x), float(event.y))
        else:
            self.window_pts[idx] = (float(event.x), float(event.y))
        if self.clipped_pts:
            self.run_clip(silent=True)
        else:
            self.redraw()

    def on_left_up(self, _event):
        self.drag_target = None

    def on_right_click(self, event):
        hit = self.find_near_vertex(event.x, event.y)
        if hit is None:
            return
        kind, idx = hit
        if kind == "subject":
            self.subject_pts.pop(idx)
        else:
            self.window_pts.pop(idx)
        self.clipped_pts = []
        self.redraw()

    def run_clip(self, silent=False):
        if len(self.subject_pts) < 3 or len(self.window_pts) < 3:
            if not silent:
                messagebox.showwarning("Ошибка", "Задайте минимум 3 вершины для многоугольника и 3 вершины для окна!")
            return
        if not is_convex(self.window_pts):
            if not silent:
                messagebox.showwarning("Ошибка", "Отсекающее окно должно быть выпуклым многоугольником!")
            return

        self.clipped_pts = sutherland_hodgman_clip(self.subject_pts, self.window_pts)
        self.status_lbl.config(
            text=f"Отсечение выполнено (Сазерленд-Ходжман) и выполнена построчная заливка. Вершин результата: {len(self.clipped_pts)}"
        )
        self.redraw()

    def redraw(self):
        self.canvas.delete("all")

        w = self.canvas.winfo_width() or 1080
        h = self.canvas.winfo_height() or 560
        for gx in range(0, w, 40):
            self.canvas.create_line(gx, 0, gx, h, fill="#f1f5f9")
        for gy in range(0, h, 40):
            self.canvas.create_line(0, gy, w, gy, fill="#f1f5f9")

        if len(self.window_pts) >= 3:
            flat_w = [c for p in self.window_pts for c in p]
            self.canvas.create_polygon(*flat_w, fill="#e0f2fe", outline="#2563eb", width=2)
        elif len(self.window_pts) == 2:
            self.canvas.create_line(*self.window_pts[0], *self.window_pts[1], fill="#2563eb", width=2)

        if len(self.clipped_pts) >= 3:
            col = self.fill_color.get()
            spans = scanline_fill_intervals(self.clipped_pts, step=2)
            for x1, y1, x2, y2 in spans:
                self.canvas.create_line(x1, y1, x2, y2, fill=col, width=2)

            flat_c = [c for p in self.clipped_pts for c in p]
            self.canvas.create_polygon(*flat_c, fill="", outline="#15803d", width=2.5)
            for i, (cx, cy) in enumerate(self.clipped_pts):
                self.canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill="#15803d", outline="white")
                self.canvas.create_text(cx, cy - 12, text=str(i), fill="#14532d", font=("Arial", 9, "bold"))

        if len(self.subject_pts) >= 2:
            n = len(self.subject_pts)
            limit = n if n >= 3 else n - 1
            for i in range(limit):
                p1 = self.subject_pts[i]
                p2 = self.subject_pts[(i + 1) % n]
                self.canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill="#dc2626", dash=(4, 3), width=1.8)

        for sx, sy in self.subject_pts:
            self.canvas.create_oval(sx - 4, sy - 4, sx + 4, sy + 4, fill="#dc2626", outline="white")

        for wx, wy in self.window_pts:
            self.canvas.create_oval(wx - 4, wy - 4, wx + 4, wy + 4, fill="#2563eb", outline="white")


        box_x1 = w - 245
        box_y1 = 15
        box_x2 = w - 15
        box_y2 = 185
        self.canvas.create_rectangle(box_x1, box_y1, box_x2, box_y2, fill="#f8fafc", outline="#94a3b8", width=1)

        lx = box_x1 + 12
        self.canvas.create_text(lx, box_y1 + 16, anchor="w", text="Легенда:", font=("Arial", 10, "bold"), fill="#0f172a")
        self.canvas.create_text(lx, box_y1 + 36, anchor="w", text="• Многоугольник", fill="#dc2626", font=("Arial", 9))
        self.canvas.create_text(lx, box_y1 + 54, anchor="w", text="• Окно отсечения", fill="#2563eb", font=("Arial", 9))
        self.canvas.create_text(lx, box_y1 + 72, anchor="w", text="• Результат (заливка)", fill="#15803d", font=("Arial", 9))

        self.canvas.create_line(box_x1 + 10, box_y1 + 88, box_x2 - 10, box_y1 + 88, fill="#cbd5e1")

        self.canvas.create_text(lx, box_y1 + 104, anchor="w", text="Управление:", font=("Arial", 10, "bold"), fill="#0f172a")
        self.canvas.create_text(lx, box_y1 + 124, anchor="w", text="ЛКМ по полю - добавить вершину", fill="#334155", font=("Arial", 9))
        self.canvas.create_text(lx, box_y1 + 142, anchor="w", text="ЛКМ по вершине - перетащить", fill="#334155", font=("Arial", 9))
        self.canvas.create_text(lx, box_y1 + 160, anchor="w", text="ПКМ по вершине - удалить", fill="#334155", font=("Arial", 9))


if __name__ == "__main__":
    root = tk.Tk()
    PolygonClipFillApp(root)
    root.mainloop()