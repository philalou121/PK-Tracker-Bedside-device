from gpiozero import LED, Button
from signal import pause
from time import sleep

led_green = LED(2)
button_up = Button(17)
is_pressed = None

if __name__ == "__main__":
    while True:
        button_up.when_pressed = led_green.on
        button_up.when_released = led_green.off

        pause()
#         if button_up.is_pressed:
#             if not is_pressed:
#                  print("pressed")
#             is_pressed = True
#         else:
#             if is_pressed:
#                 print("not")
#             is_pressed = False
#         sleep(0.1)
#         led_green.on()
#         sleep(1)
#         led_green.off()
#         sleep(1)
