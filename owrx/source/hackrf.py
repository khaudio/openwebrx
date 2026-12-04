from owrx.source.soapy import SoapyConnectorSource, SoapyConnectorDeviceDescription
from owrx.form.input import Input
from owrx.form.input.device import BiasTeeInput
from owrx.form.input.validator import Range
from typing import List


class HackrfSource(SoapyConnectorSource):
    def getSoapySettingsMappings(self):
        mappings = super().getSoapySettingsMappings()
        mappings.update({"bias_tee": "bias_tx"})
        return mappings

    def getDriver(self):
        return "hackrf"


class HackrfDeviceDescription(SoapyConnectorDeviceDescription):
    def getName(self):
        return "HackRF"

    def supportsPpm(self):
        # not implemented by the SoapySDR module.
        # see discussion here: https://groups.io/g/openwebrx/topic/78339109
        return False

    def getInputs(self) -> List[Input]:
        return super().getInputs() + [BiasTeeInput()]

    def getDeviceOptionalKeys(self):
        return super().getDeviceOptionalKeys() + ["bias_tee"]

    def getProfileOptionalKeys(self):
        return super().getProfileOptionalKeys() + ["bias_tee"]

    def getGainStages(self):
        return ["LNA", "AMP", "VGA"]

    def getGainStageRanges(self):
        # in dB: the amplifier before the mixer in steps of 8, the one at the antenna on or off
        # (any value above zero turns it on), the one before the converter in steps of 2
        return {"LNA": (0, 40, 8), "AMP": (0, 1, 1), "VGA": (0, 62, 2)}

    def getSampleRateRanges(self) -> List[Range]:
        return [Range(500000, 28000000)]
