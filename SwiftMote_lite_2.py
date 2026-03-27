import asyncio
import importlib
import json
import math
import struct
import warnings
import time
import threading
import re
import os
import pandas
import subprocess
import numpy as np

from signal import pause
from Electrode_lite import *
from Data_processing import *
from gpiozero import LED, Button
import pickle
import datetime
from Arduino_comm import *
from Tests_lite import Test
from Plots import Plot
from values import Experiment_c
from values import Electrode_c
from values import Titration_c
from values import Test_c
from Titrations_lite import *

import serial.tools.list_ports

led_green = LED(3)
led_blue = LED(2)
led_red = LED(4)
button_up = Button(17)
button_down = Button(15)
button_go = Button(14)
button_firstmenu = Button(18)
button_back = Button(24)
button_next = Button(22)
button_left = Button(23)
button_right = Button(27)
#app.where, make a table of menus and indicators, function that controls where it is and buttons going forward and backwards
address_default = 'FE:B7:22:CC:BA:8D'
uuids_default = ['340a1b80-cf4b-11e1-ac36-0002a5d5c51b', ]
write_uuid = '330a1b80-cf4b-11e1-ac36-0002a5d5c51b'

sender_battery_voltage = "battery_voltage"
SUPPRESS_WARNINGS = True
if SUPPRESS_WARNINGS:
    warnings.filterwarnings("ignore")


class App():

    def __init__(self, loop: asyncio.AbstractEventLoop):
        """:param loop: parent event loop for asynchronous execution, it is not unique in this app"""
        super().__init__()

        self.new_data = {}
        self.loop = loop

        self.path_list = []
        #self.output_path = os.getcwd() + "/Lite_trial/Out"#"/home/pi/Documents/RPi-laptop/output"
        self.data_path = "/home/pi/.local/lib/python3.10/site-packages" + "/Lite_trial/data" #"/home/pi/Documents/RPi-laptop/data"
        
        self.electrode_list = {}
        self.current_electrode = None
        self.raw_data_df = None
        self.thread_result = -1
        self.data_received = False
        self.continuous_running = False
        self.ref_gain = 0
        self.measure_num = 0
        self.name = ""
        ################################################# Menu bar #######################################################
        self.tasks = {}  # list of tasks to be continuously executed at the same time (asynchronously, not in parallel)
        # self.stages = ["menu", "pH", "measure"]
        self.stages = ["menu", "measure"]
        self.current_stage = 0
        # self.pH_val = 7.40001
        ###############################################################################################################

        

        #################################################################
        # Testing purposes
        #self.time_type = True
        #################################################################

        # Titrations
        tit_vanco = titration(True, "Vancomycin")
        tit_roc = titration(True, "Rocuronium")
        tit_cocaine = titration(True, "Cocaine")
        tit_met = titration(True, "Methotrexane")
        tit_dox = titration(True, "Doxorubicin")
        tit_prop = titration(True, "Propofol")
        tit_vanco.top = 57.082714717225016
        tit_vanco.bottom = 0.13240282468741563
        tit_vanco.ec50 = 7.397343232759163 * 10 ** (-5)
        tit_vanco.nh = 1.1847734141558732
        tit_vanco.start_zone_t = 6 * 10 ** (-6)  # Lower Bound of therapeutic zone
        tit_vanco.end_zone_t = 35 * 10 ** (-6)  # Higher Bound of therapeutic zone (anything above is toxic)
        tit_roc.top = 105.14212929292569
        tit_roc.bottom = 0.9090873154743735
        tit_roc.ec50 = 0.00016170846129972958
        tit_roc.nh = 0.842027543661812
        tit_roc.start_zone_t = 2 * 10 ** (-6)
        tit_roc.end_zone_t = 50 * 10 ** (-6)
        tit_prop.start_zone_t = 1.4 * 10 ** (-6)
        tit_prop.end_zone_t = 22.5 * 10 ** (-6)
        self.tit_list = [tit_cocaine, tit_dox, tit_met, tit_prop, tit_roc, tit_vanco]
        self.current_tit_num = 5
        self.current_tit = self.tit_list[self.current_tit_num]
        self.test = None
        #threading.Thread(target=self.button_try).start()
        
        self.init_controls() # If you want things to get initialized before running, put them before this line!!!
        self.tasks["stages_fct"] = loop.create_task(self.stages_fct(), name="stages_fct")
    async def stages_fct(self):
        print("start")
        def upstage():
            if self.current_stage < len(self.stages)-1:
                self.current_stage = self.current_stage + 1
        
        def downstage():
            if self.current_stage > 0:
                self.current_stage = self.current_stage - 1
        def gostage():
            self.current_stage = len(self.stages)-1
        
        def topstage():
            self.current_stage = 0
        
        #button_up.when_pressed = led_blue.on
        #button_up.when_released = led_blue.off #self.change_tit_up
        button_next.when_pressed = upstage
        button_back.when_pressed = downstage
        button_go.when_pressed = gostage
        button_firstmenu.when_pressed = topstage
        print('Colin Robinson')
        time.sleep(3)  # This sleep is very important. Arduino takes a few seconds to wake up and be able to react to commands. If you send this out too soon, the menu will not appear
        print('Yo')
        self.tasks["menu"] = loop.create_task(self.menu(), name="menu")
        previous_stage = 0
        
        while True:
            if previous_stage != self.current_stage:
                if previous_stage == len(self.stages)-1:
                    self.test.stop_continuous = True
                    self.arduino.send_concentration("Saving...")
                    if self.raw_data_df is not None:
                        print("Hi")
                        while self.continuous_running == True:
                            await asyncio.sleep(0.5)  # try 0 eventually
                    else:
                        print("sup")
                        try:
                            threading.Thread(target=self.go).cancel()
                        except:
                            pass
                        print("done")
                        self.continuous_running = False
                        await asyncio.sleep(3)
                
            #     if self.current_stage == 0:
            #         self.tasks["menu"] = loop.create_task(self.menu(), name="menu")
            #     if self.current_stage == 1:
            #         self.tasks["pH"] = loop.create_task(self.pH(), name="pH")
            #     if self.current_stage == 2:
            #         threading.Thread(target=self.go).start()
            #     previous_stage = self.current_stage
            #     print(previous_stage)
            # await asyncio.sleep(0.5)
                if self.current_stage == 0:
                    self.tasks["menu"] = loop.create_task(self.menu(), name="menu")
                if self.current_stage == 1:
                    threading.Thread(target=self.go).start()
                previous_stage = self.current_stage
                print(previous_stage)
            await asyncio.sleep(0.5)
                
    # async def pH(self):
    #     print("not hi")
    #     if self.current_stage == 1:
    #         print("hi")
    #
    #         num = ['a','b','c']
    #         self.cur_num = 0
    #         big = 1
    #         small = 2
    #
    #         digits = self.divide_digits(self.pH_val, big, small)
    #         self.arduino.send_concentration("pH")
    #
    #         def next_dig():
    #             self.cur_num = self.cur_num + 1
    #             if self.cur_num == len(num):
    #                 self.cur_num = 0
    #             self.arduino.send_concentration(num[self.cur_num])
    #
    #         def prev_dig():
    #             if self.cur_num == 0:
    #                 self.cur_num = len(num) - 1
    #             else:
    #                 self.cur_num = self.cur_num -1
    #             self.arduino.send_concentration(num[self.cur_num])
    #
    #         def up_dig():
    #             digits[self.cur_num] = digits[self.cur_num] + 1
    #             if digits[self.cur_num] > 9:
    #                 digits[self.cur_num] = 0
    #             print(digits)
    #             self.pH_val = self.assemble_digits(digits, big, small)  + 0.00001 # KEEP THESE!!! Otherwise, you lose a digit! (I'm not threatening to cut off one of your fingers, I'm talking about the number digits. No seriously, if you move while your last digit is 0, it will pretend that digit never existed.)
    #             print(self.pH_val)
    #             self.arduino.send_concentration(self.pH_val)
    #
    #         def down_dig():
    #             digits[self.cur_num] = digits[self.cur_num] - 1
    #             if digits[self.cur_num] < 0:
    #                 digits[self.cur_num] = 9
    #             print(digits)
    #             self.pH_val = self.assemble_digits(digits, big, small) + 0.00001
    #             print(self.pH_val)
    #             self.arduino.send_concentration(self.pH_val)
    #
    #         button_right.when_pressed = next_dig
    #         button_left.when_pressed = prev_dig
    #         button_up.when_pressed = up_dig
    #         button_down.when_pressed= down_dig
    #         await asyncio.sleep(2)
    #         print("val: ", self.pH_val)
    #         self.arduino.send_concentration(self.pH_val)
    #         while current_stage == 1:
    #             await asyncio.sleep(0.1)
    #     else:
    #         await asyncio.sleep(0.1)
        
        
        
    def go(self):
        print("go")
        def start_electrode():
            base_name = "electrode"
            number = 0
            while os.path.isfile(
                    f"{self.data_path}/{base_name}_{number}"):
                number += 1
            name = f"{base_name}_{number}"
            self.electrode_list[name] = Electrode(name)
            self.electrode_list[name].save(self.data_path)
            load_electrode(name)
            self.raw_data_df = None
            self.current_electrode = self.electrode_list[name]
            self.raw_data_df = None

        def load_electrode(name):
            with open(f"{self.data_path}/{name}", "rb") as f:
                self.electrode_list[name] = pickle.load(f)

        
        time.sleep(1)
        self.arduino.send_concentration("measure")
        time.sleep(3)
        self.arduino.send_concentration("Starting experiment")
        ###Ajout
        start_electrode()
        print("elec started")
        def start_experiment():
            base_name = "experiment"
            number = 0
            self.measure_num = 0
            while os.path.isfile(
                    f"{self.data_path}/{base_name}_{number}"):
                number += 1
            self.name = f"{base_name}_{number}"
            electrode = self.current_electrode
            electrode.create_experiment(self.name)
            print(f"{self.name} created successfully")
            electrode.save(self.data_path)


        # ############################# Experiment type selection from selected Experiment ######################################################

        #self.test_cBox = Test_c()



        ############################################### Results ##################################################

        def Force_Create_SWV():
            print("name: ", self.name)
            return self.current_electrode.get_tests(self.name)["SWV"]

        def run_test_thread(test, comport):
            self.thread_result = test.run_test(comport, 115200)

        def handle_test_results_delayed(test):
            print("delayed")
            while self.thread_result == -1:
                time.sleep(0.1)  # Sleep for 100ms
                
            handle_test_results(test)  # Call handle_test_results once result is not -1
            self.data_received = True

        def handle_test_results(test):
            print("handling")
            if self.thread_result == 1:
                self.current_electrode.save(self.data_path)
                self.calculate_concentration()
            elif not self.continuous_running:
                messagebox.showerror('Error 2', self.thread_result.__str__())
            else:
                if self.thread_result == "Test stopped by user":
                    messagebox.showerror('Error', self.thread_result.__str__())
                else:
                    print('Error', self.thread_result.__str__())
            self.thread_result = -1

        def run_test(test: Test):
            self.test_runned = True
            self.thread_result == -1
            self.data_received = False
            ## ajout comm8
            comport = '/dev/'+ self.port_Kick
            threading.Thread(target=run_test_thread, args=(test, comport)).start()
            handle_test_results_delayed(test)

        def run_continuous_test(test:Test):
            test.stop_continuous = False
            self.continuous_running = True
            self.test = test

            def run_test_and_update_gui():
                try:
                    run_test(test)
                    index = 0
                    if not test.stop_continuous:
                        while self.data_received == False:
                            pass
                        run_test_and_update_gui()
                    else:
                        self.continuous_running = False
                except Exception as e:
                    messagebox.showerror('Error 2', e.__str__())

            run_test_and_update_gui()  # Start the continuous test
        start_experiment()
        
        

        test = Force_Create_SWV()
        time.sleep(0.5)
        run_continuous_test(test)
        
    def divide_digits(self, number, big_numbers, small_numbers):
        
        numb = [0, 0, 0]
        print(big_numbers+small_numbers-1)
        
        for i in range(big_numbers+small_numbers):
            numb[i] = int(number/(10**(big_numbers - 1 - i)))%10
        return numb
    
    def assemble_digits(self, numb, big_numbers, small_numbers):
        number = 0
        for i in range(big_numbers+small_numbers):
            number = number + numb[i] * 10 ** (big_numbers - 1 - i)
        return number

    async def menu(self):
        #time.sleep(3)
        if self.current_stage == 0:
            time.sleep(1)

            self.arduino.send_concentration("menu")  # I'm sending a message to go to menu because if Arduino goes to menu automatically, it will get there before Pi is ready, which may confuse and annoy users. You do not want to confuse and annoy doctors in an emergency surgery situation.
            time.sleep(2)
            self.arduino.send_concentration(self.current_tit.name)
            
            
            button_up.when_pressed = self.change_tit_up
            button_down.when_pressed = self.change_tit_down
            while self.current_stage == 0:
                await asyncio.sleep(0.1)
        else:
            await asyncio.sleep(1)
        
    def change_tit_up(self):
        self.current_tit_num = self.current_tit_num - 1
        if self.current_tit_num < 0:
            self.current_tit_num = 5
        self.current_tit = self.tit_list[self.current_tit_num]
        self.arduino.send_concentration(self.current_tit.name)
        
    def change_tit_down(self):
        self.current_tit_num = self.current_tit_num + 1
        if self.current_tit_num > 5:
            self.current_tit_num = 0
        self.current_tit = self.tit_list[self.current_tit_num]
        self.arduino.send_concentration(self.current_tit.name)
    # def create_directories(self, dir_list):
    #     for path in dir_list:
    #         if not os.path.exists(path):
    #             os.makedirs(path)
    def button_try(self):
        button_up.when_pressed = led_green.on
        button_up.when_released = led_green.off
        pause()

    def init_controls(self):

        """Initializes controls param master: reference to parent object """
        
        
        ######################################## Info screen params ########################################################################

        ################################################################################################################
        ###AJOUT
                #################################################################
        # Comm ports
        try:
            result = subprocess.run(['ls','-l','/dev/serial/by-id/'], stdout=subprocess.PIPE, text=True)
            output = result.stdout
            lines = output.split('\n')
            line_a = [line for line in lines if 'Arduino' in line]
            line_s = [line for line in lines if 'SparkFun' in line]
        except:
            output = serial.tools.list_ports.comports()
            print(output)
            line_a = []
            line_s = []
            for port, id_human, bla in sorted(output):  # Add all ports to the list sort it.
                print(port)
                print(blu)
                print(bla)
                if 'Arduino' in id_human:
                    line_a.append(port)
                elif 'Sparkfun' in port:
                    line_s.append(port)

        self.port_arduino = str([line.split('->')[1].strip().split('/')[-1] for line in line_a]).strip("[]").strip("''")
        print("Ard found")
        print(self.port_arduino)
        self.port_Kick = str([line.split('->')[1].strip().split('/')[-1] for line in line_s]).strip("[]").strip("''")
        print("kick_found")
        print(self.port_Kick)
        self.arduino = Arduino_com(self.port_arduino)
        print("???")

        

    def process_packet(self, data, time_delivered):
        """Processes a packet and returns transaction when finalized
        Worst part of the code, needs to be optimized, but I don't know how"""
        transaction_finished = None

        if "transaction_in_progress" not in dir(self):  # if not defined, create new transaction
            self.transaction_in_progress = Transaction()  # Transaction object, called only when the app starts
        #  -1: transaction is complete, -2: transaction was just completed because new transaction code was detected
        if self.transaction_in_progress.add_packet(data=data, time_delivered=time_delivered) in [-1, -2]:
            # if error, maybe it is beginning of a new transaction? Try to add packet second time
            transaction_finished = self.transaction_in_progress  # save reference of the previous transaction that has completed
            self.transaction_in_progress = Transaction()  # create a new Transaction object, used in the following transactions
            # -2 should never happen
            if self.transaction_in_progress.add_packet(data=data, time_delivered=time_delivered) == -1:
                # self.print("Error of starting new transaction, datahex: ", datahex)
                return -1, None

        if transaction_finished is not None and transaction_finished.finalized:
            return 0, transaction_finished
        if self.transaction_in_progress.finalized:  # Will execute only if 1 packet was expected, in theory
            return 0, self.transaction_in_progress
        else:
            # self.print("Transaction is not complete yet")
            return -2, None

    def led_indication(self, concentration):
        #led_red.on()
        #led_blue.on()
        #led_green.on()
        
        if concentration < self.current_tit.start_zone_t:
            led_red.off()
            led_green.off()
            led_blue.on()
        elif self.current_tit.start_zone_t <= concentration <= self.current_tit.end_zone_t:
            led_red.off()
            led_blue.off()
            led_green.on()
        elif concentration > self.current_tit.end_zone_t:
            led_blue.off()
            led_green.off()
            led_red.on()
        else:
            led_blue.on()
            led_red.on()
            led_green.on()

    def calculate_concentration(self):
        try:
            self.raw_data_df = self.current_electrode.get_tests(self.name)['SWV'].get_df()
            
            i = len(self.raw_data_df['raw_voltages']) - 1  # Index for the last row
            
            g = self.raw_data_df['peak_current'].iloc[i]
            print("g0: ", g)
            bascof = self.raw_data_df["baseline"].iloc[i]
            print("bascof: ", bascof)
            volt = self.raw_data_df["peak_voltage"].iloc[i]
            bastop = bascof[0]*volt+bascof[1]
            print("bastop: ", bastop)
            g = g - bastop
            print("g1: ", g)
            maximum_gain = g
            concentration = "NA"
            if self.measure_num < 2:
                concentration = "Calibrating ("
                concentration = concentration + self.measure_num.__str__() + "/2)"
                print(concentration)
                self.arduino.send_concentration(concentration)

                self.measure_num += 1
            elif self.measure_num == 2:
                self.ref_gain = maximum_gain
                concentration = "Calibrating ("
                concentration = concentration + self.measure_num.__str__() + "/2)"
                print(concentration)
                self.arduino.send_concentration(concentration)
                
                self.measure_num += 1
            # normalized
            else:
                maximum_gain = maximum_gain / self.ref_gain
                maximum_gain = (maximum_gain - 1) * 100
                print(self.current_tit)
                concentration = self.current_tit.get_con(maximum_gain)
                c_format = "{:.2e}".format(concentration)
                self.arduino.send_concentration(c_format)
                self.led_indication(concentration)


            #if self.isHill:
            #    top, bottom, ec50, nH = self.hf.params
            #    print("top ", top, "bottom ", bottom)
            #    print("max gain ", maximum_gain)
            #    if bottom <= maximum_gain <= top:
            #        if not np.isnan(ec50 * (((bottom - maximum_gain) / (maximum_gain - top)) ** (1 / nH))):
            #            concentration = ec50 * (((bottom - maximum_gain) / (maximum_gain - top)) ** (1 / nH))
            #    else:
            #        concentration = "outRange"
            #else:
            #    concentration = (maximum_gain - self.linear_coefs[1]) / self.linear_coefs[0]

            print("Concentration: ", concentration)
        
        except Exception:
            print("and here")
            debug()
            pass


class StableWaiter:
    """Generates intervals between executions of certain parts of code;
    two methods: constant time, and percentage of total execution time """

    def __init__(self, interval=1.0, percentage_of_time=10):
        self.interval = interval
        self.duty_cycle = percentage_of_time / 100
        self.t1 = datetime.datetime.now(datetime.timezone.utc)

    async def wait_async(self):
        """Waits at approximately the same intervals independently of CPU speed
        (if CPU is faster than certain threshold)
        This is not mandatory, but makes UI smoother
        Can be roughly simplified with asyncio.sleep(interval)"""

        t2 = datetime.datetime.now(datetime.timezone.utc)
        previous_frame_time = ((t2 - self.t1).total_seconds())
        self.t1 = t2
        await asyncio.sleep(min((self.interval * 2) - previous_frame_time, self.interval))

    async def wait_async_constant_avg_time(self):
        """Waits constant average time as a percentage of total execution time
        O(1) avg difficulty, used to accelerate O(N^2) or worse algorithms by running them less frequently as N increases
        This is not mandatory, but makes UI smoother
        Can be roughly simplified with asyncio.sleep(interval), for example, it is used by autosaving in this app"""

        t2 = datetime.datetime.now(datetime.timezone.utc)
        previous_frame_time = ((t2 - self.t1).total_seconds())
        self.t1 = t2

        await asyncio.sleep(previous_frame_time / self.duty_cycle - previous_frame_time)


    def print(self, all_datapoints):
        pass


if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    app = App(loop)
    loop.run_forever()
# Thank you Hannah Montana for blessing this code