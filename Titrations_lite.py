import json
from Data_processing import extract_gains
import pandas as pd
import pickle
import numpy as np

class titration():
    def __init__(self, is_Hill, name):
        self.is_hill = is_Hill  # True if Hill fit, False if Linear fit.
        self.name = name        # Name of target
        self.top = 0            # Hill fit parameters. See https://pypi.org/project/hillfit/
        self.bottom = 0
        self.ec50 = 0
        self.nh = 0
        self.coefup = 0         # Linear fit parameters.y = x*coefbot+coefup
        self.coefbot = 0
        self.cp50 = 0           # Critical point, aka toxicity
        self.start_zone_t = 0   # Start of therapeutic zone
        self.end_zone_t = 0     # End of therapeutic zone (aka start of danger zone)

    def set_param(self, to, bo, ec=0, nhn=0):
        if self.is_hill:
            self.top = to
            self.bottom = bo
            self.ec50 = ec
            self.nh = nhn
        else:
            self.coefup = to
            self.coefbot = bo

    def set_critical_points(self, start, end, toxic):
        self.cp50 = toxic
        self.end_zone_t = end
        self.start_zone_t = start

    def get_tox(self):
        return self.cp50

    def get_start(self):
        return self.start_zone_t

    def get_end(self):
        return self.end_zone_t

            
    def get_con(self, gain):
        if self.is_hill:  # The Hill Fit has two asymptotes. Gain may find itself out of these limits.
            if self.bottom <= gain and gain <= self.top: # If gain is in between asymptotes, calculate concentration as usual
                if not np.isnan(self.ec50 * (((gain - self.bottom) / (self.top - gain)) ** (1 / self.nh))):
                    con = (self.ec50 * (((gain - self.bottom) / (self.top - gain)) ** (1 / self.nh)))
            # elif gain < self.bottom:  # If gain is below lower limit, multiply by ridiculously low number
            #     if not np.isnan(self.ec50 * ((abs((gain - self.bottom) / (self.top - gain))) ** (1 / self.nh))):
            #         con = ((10 ** -11) * self.ec50 * ((abs((gain - self.bottom) / (self.top - gain))) ** (1 / self.nh)))
            elif gain < self.bottom:  # If gain is below lower limit, multiply by ridiculously low number
                if not np.isnan(self.ec50 * ((abs((gain - self.bottom) / (self.top - gain))) ** (1 / self.nh))):
                    con = ((0) * self.ec50 * ((abs((gain - self.bottom) / (self.top - gain))) ** (1 / self.nh)))
            elif gain > self.top: # If gain is above higher limit, multiply by big number
                if not np.isnan(self.ec50 * ((abs((gain - self.bottom) / (self.top - gain))) ** (1 / self.nh))):
                    con = ((10**2) * self.ec50 * ((abs((gain - self.bottom) / (self.top - gain))) ** (1 / self.nh)))
            
        else:
            con = (gain - self.coefup) / self.coefbot
        return con

