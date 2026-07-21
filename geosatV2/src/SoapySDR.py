# Dummy SoapySDR framework for offline simulation
class Device:
    @staticmethod
    def enumerate(*args, **kwargs):
        return [] # Return 0 devices found cleanly

class Kwargs:
    def __init__(self, *args, **kwargs):
        pass