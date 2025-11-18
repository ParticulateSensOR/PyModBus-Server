#---------------------------------------------------------------------------
# Async Modbus server for Raspberry Pi using PyModbus 3.11
# Created for Pierra SensORS by CRS
#---------------------------------------------------------------------------#
import os, sys
import numpy
import logging
import asyncio
from pymodbus.server import StartAsyncTcpServer
from pymodbus.pdu.device import ModbusDeviceIdentification
from pymodbus.datastore import ModbusSequentialDataBlock
from pymodbus.datastore import ModbusDeviceContext, ModbusServerContext

#---------------------------------------------------------------------------#
# Setup configuration
#---------------------------------------------------------------------------#
DataOutDirectory = "/media/particulatepi/data/PMoutputData/"
sensorType = "PMS5003st"
delaytime = 45  # seconds
RPiIP = "192.168.13.121"
number_of_channels_per_sensor = 17
nSensor = 3

SensorDataDir = [
    f"{DataOutDirectory}{sensorType}_sn1_1Min.txt",
    f"{DataOutDirectory}{sensorType}_sn2_1Min.txt",
    f"{DataOutDirectory}{sensorType}_sn3_1Min.txt"
]

ModbusPort = 5020
ServerfileLog = f"{DataOutDirectory}_Server_Log.txt"

#---------------------------------------------------------------------------#
# Setup logging
#---------------------------------------------------------------------------#
logger = logging.getLogger("ModbusServer")
logger.setLevel(logging.INFO)

formatter = logging.Formatter('%(asctime)s:%(filename)s:%(funcName)s:%(levelname)s:%(levelno)s:%(message)s')
file_handler = logging.FileHandler(ServerfileLog)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

#---------------------------------------------------------------------------#
# Initialize Modbus datastore
#---------------------------------------------------------------------------#
nSpace = 60  # or nSensor * number_of_channels_per_sensor
store = ModbusDeviceContext(
    di=ModbusSequentialDataBlock(0, [111] * nSpace),
    co=ModbusSequentialDataBlock(0, [333] * nSpace),
    hr=ModbusSequentialDataBlock(0, [0] * nSpace),
    ir=ModbusSequentialDataBlock(0, [444] * nSpace)
)
context = ModbusServerContext(devices=store, single=True)

#---------------------------------------------------------------------------#
# Server identity
#---------------------------------------------------------------------------#
identity = ModbusDeviceIdentification()
identity.VendorName = 'pymodbus'
identity.ProductCode = 'PM'
identity.VendorUrl = 'http://github.com/bashwork/pymodbus/'
identity.ProductName = 'pymodbus Server'
identity.ModelName = 'pymodbus Server'
identity.MajorMinorRevision = '1.0'

#---------------------------------------------------------------------------#
# Async updating writer
#---------------------------------------------------------------------------#
async def updating_writer(context, nSensor, CSVdataLIST, delaytime):
    while True:
        try:
            # Initialize all values to 999
            values = [999] * (number_of_channels_per_sensor * nSensor)

            # Loop through each sensor
            for iSensor in range(nSensor):
                offset = iSensor * number_of_channels_per_sensor
                csv_file = CSVdataLIST[iSensor]

                try:
                    with open(csv_file, "r") as f:
                        last_line = f.readlines()[-1]
                        for iVar in range(number_of_channels_per_sensor):
                            val = int(float(last_line.split(',')[iVar]))
                            val = abs(val)  # <-- take absolute value to prevent negatives
                            values[offset + iVar] = val
                            
                except FileNotFoundError:
                    logger.info(f"File not found: {csv_file}. Skipping update.")
                except Exception as e:
                    logger.info(f"Error parsing {csv_file}: {e}")

            # Write values to input registers (address 0)
            context[0].setValues(4, 0, values)
            logger.info(f"Updated Modbus registers: {values}")

        except Exception as e:
            logger.error(f"Error in updating_writer: {e}")

        await asyncio.sleep(delaytime)

#---------------------------------------------------------------------------#
# Async main server runner
#---------------------------------------------------------------------------#
async def run_server():
    # Start the periodic update task
    asyncio.create_task(updating_writer(context, nSensor, SensorDataDir, delaytime))

    # Start the Modbus server
    logger.info("Starting Modbus server...")
    try:
        await StartAsyncTcpServer(context=context, identity=identity, address=(RPiIP, ModbusPort))
    except Exception as e:
        logger.error(f"Failed to start Modbus server: {e}")
        sys.exit(1)

#---------------------------------------------------------------------------#
# Entry point
#---------------------------------------------------------------------------#
if __name__ == "__main__":
    asyncio.run(run_server())

