import serial

class Arduino_com():
    def __init__(self, port):
        self.ser = serial.Serial('/dev/'+ port, 9600, timeout=1)

    def send_concentration(self, value):
        try:
            print(value)
            value_str = str(value)
            self.ser.write(value_str.encode())
            print("Success")
        except Exception as e:
            print(f"Error: {e}")