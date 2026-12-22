
import math
from math import hypot

class Pendulum:

    def __init__(self, length=190, rest_angle=0):

        self.length = length

        self.rest_angle = math.radians(rest_angle)

        self.angle = self.rest_angle

        self.velocity = 0.0

        self.gravity = 1500
        self.damping = 1.2

    def update(self, dt):

        acceleration = (
            -(self.gravity / self.length)
            * math.sin(self.angle - self.rest_angle)
            - self.damping * self.velocity
        )

        self.velocity += acceleration * dt
        self.angle += self.velocity * dt

        limit = math.radians(65)

        if abs(self.angle) > limit:

            self.angle = max(
                -limit, min(limit, self.angle)
            )

            self.velocity = 0

    def position(self, anchor_x, anchor_y):

        x = (
            anchor_x
            + self.length * math.sin(self.angle)
        )

        y = (
            anchor_y
            + self.length * math.cos(self.angle)
        )

        return x, y



class FlexibleRope:

    def __init__(self, length=200, segments=20):
        self.length = length
        self.segments = segments
        self.gravity = 1500
        self.damping = 0.993
        self.target = None

        self.points = [
            [0.0, i * length / segments]
            for i in range(segments + 1)
        ]

        self.previous = [
            p.copy() for p in self.points
        ]

        self.dt = 1 / 120

    def set_length(self, length):
        self.length = max(30, length)

    def drag_to(self, x, y):
        self.target = (x, y)

    def release(self, vx=0, vy=0):
        self.target = None

        x, y = self.points[-1]

        self.previous[-1] = [
            x - vx * self.dt,
            y - vy * self.dt
        ]

    def impulse(self, vx, vy):
        self.previous[-1][0] -= vx * self.dt
        self.previous[-1][1] -= vy * self.dt

    def update(self, anchor_x, anchor_y, dt=1/120):

        self.dt = dt
        self.points[0] = [anchor_x, anchor_y]
        self.previous[0] = [anchor_x, anchor_y]

        target = self.target

        if target is not None:
            dx = target[0] - anchor_x
            dy = target[1] - anchor_y
            distance = hypot(dx, dy)

            if distance > self.length:
                scale = self.length / distance
                target = (
                    anchor_x + dx * scale,
                    anchor_y + dy * scale
                )

        # Apply gravity and momentum
        for i in range(1, len(self.points)):

            x, y = self.points[i]
            px, py = self.previous[i]

            vx = (x - px) * self.damping
            vy = (y - py) * self.damping

            self.previous[i] = [x, y]

            self.points[i] = [
                x + vx,
                y + vy + self.gravity * dt * dt
            ]

        segment_length = self.length / self.segments

        # Maintain flexible rope constraints
        for _ in range(25):

            self.points[0] = [anchor_x, anchor_y]

            if target is not None:
                self.points[-1] = list(target)

            for i in range(self.segments):

                a = self.points[i]
                b = self.points[i + 1]

                dx = b[0] - a[0]
                dy = b[1] - a[1]

                distance = hypot(dx, dy)

                if distance < 0.0001:
                    continue

                error = (
                    distance - segment_length
                ) / distance

                wa = 0.0 if i == 0 else 1.0

                wb = (
                    0.0
                    if i == self.segments - 1
                    and target is not None
                    else 1.0
                )

                total = wa + wb

                if total == 0:
                    continue

                a[0] += dx * error * wa / total
                a[1] += dy * error * wa / total

                b[0] -= dx * error * wb / total
                b[1] -= dy * error * wb / total

        if target is not None:
            self.points[-1] = list(target)

    def get_position(self):
        return tuple(self.points[-1])

    def get_points(self):
        return self.points

