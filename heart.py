import turtle
import math

screen = turtle.Screen()
screen.bgcolor("black")

t = turtle.Turtle()
t.speed(0)
t.hideturtle()
t.penup()

# Soft pastel pink
t.color("#FFC0CB")   # Try #FFD1DC, #F8C8DC, #E6E6FA, #B8F2E6 too

for scale in range(11, 17):
    for i in range(120):

        angle = i * (math.pi * 2) / 120

        x = 16 * (math.sin(angle) ** 3) * scale
        y = (
            13 * math.cos(angle)
            - 5 * math.cos(2 * angle)
            - 2 * math.cos(3 * angle)
            - math.cos(4 * angle)
        ) * scale

        t.goto(x, y)
        t.write(
            "I LOVE U",
            align="center",
            font=("Segoe Script", 9, "bold")   # Change if not available
        )

turtle.done()