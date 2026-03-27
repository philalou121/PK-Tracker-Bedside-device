import datetime
from tkinter import messagebox
import pandas as pd
import serial
from Data_processing import extract_gains
from Utils import debug
import time
import numpy as np

epsilon = 1e-30

class Test:
    def __init__(self, test_type: str):
        self.type = test_type
        self.stop_test_flag = False
        self.stop_continuous = False
        self.steps = 0
        self.parameters = {
            "E1": -50,
            "E2": -360,
            "Ep": 1,
            "Gain": 0,
            "Rload": 10,
            "Rtia": 2200000
        }
        self.results = pd.DataFrame(
            columns=[
                "time",
                "raw_voltages",
                "raw_currents",
                "baseline",
                "normalized_gain",
                "peak_voltage",
                "peak_current",
                "half_heigths",
                "smooth_data",
                "concentration",
                "frequency"
            ])

    def update_param(self, params: dict) -> bool:
        try:
            self.parameters.update(params)
        except Exception:
            return debug()
        return True

    def get_params(self) -> dict:
        return self.parameters

    def get_index(self):
        return self.results.index

    def get_df(self) -> pd.DataFrame:
        return self.results

    def add_result(self, index: int, _time: float, _voltage: list[float], _current: list[float], frequency: float,
                   concentration: float = None) -> int:
        try:
            data = extract_gains(_voltage, _current)
            self.results.loc[index] = [
                _time,
                _voltage,
                _current,
                list(data["baseline coefs"]),
                list(data["gain coefs"]),
                data["peak voltage"],
                data["peak current"],
                data["half-height voltages"],
                list(data["smooth_data"]),
                concentration,
                frequency
            ]
            self.results.sort_index(axis=0, inplace=True)
            return 1
        except Exception:
            return debug()

    def run_test(self, comport, baudrate):
        pass

    def stop_test(self):
        self.stop_test_flag = True
        self.stop_continuous = True

    def get_steps(self):
        if self.parameters["E1"] < 0 and self.parameters["E2"] < 0:
            self.steps = abs(int(abs(self.parameters["E1"]) + self.parameters["E2"])) + 1
        elif self.parameters["E1"] > 0 and self.parameters["E2"] > 0:
            self.steps = abs(int(abs(self.parameters["E1"]) + self.parameters["E2"])) + 1
        else:
            self.steps = int(abs(self.parameters["E1"]) + abs(self.parameters["E2"])) + 1




class SWV(Test):
    def __init__(self):
        super(SWV, self).__init__("SWV")
        self.parameters.update({"Frequency": 80})
        self.parameters.update({"Amplitude": 25})


    def run_test(self, comport, baudrate):
        ## do the experiment
        self.stop_test_flag = False  # Reset the stop flag before running the test
        dt = datetime.datetime.now()
        dt = float(dt.timestamp() / 86400)
        ser = serial.Serial(port=comport, baudrate=baudrate)
        ser.read_all()
        data = "SWV,"
        # print(f"SWV data:")
        for param, value in self.parameters.items():
            data = data + f"{param}:{value},"
        #     print(f"{param}:{value},")
        data = data[:-1]
        ser.write(data.encode())
        _time = []
        _voltage = []
        _current = []
        _index = self.results.shape[0]
        while not self.stop_test_flag:
            try:
                if int(ser.inWaiting()) > 0:
                    data = ser.read(size=ser.inWaiting()).decode()
                    lines = data.split('\n')

                    for line in lines:
                        line = line.strip()
                        if "Done" in line:
                            return self.add_result(_index, dt, _voltage, _current, self.parameters["Frequency"])
                        elif "time:" in line:
                            lst = line.split(",")
                            _time.append(float(lst[0].split(":")[1]))
                            _voltage.append(float(lst[1].split(":")[1]))
                            #print("voltage: ", float(lst[1].split(":")[1]))
                            _current_value = lst[2].split(":")[1].strip()  # Remove unwanted characters
                            # Try to convert the cleaned string to a float
                            #time.sleep(0.005)
                            try:
                                _current.append(float(_current_value))
                            except ValueError:
                                print('VALUE ERROR')
                                print(_current_value)
                                print(_current_value.split("/"))
                        else:
                            break
            except Exception:
                print("prob")
                return debug()
        if self.stop_test_flag:
            self.stop_test_flag = False
            return "Test stopped by user"
        return self.add_result(_index, dt, _voltage, _current, self.parameters["Frequency"])




if __name__ == "__main__":
    pass