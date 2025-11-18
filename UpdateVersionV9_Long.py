#---------------------------------------------------------------------------
# Async Modbus server for Raspberry Pi using PyModbus 3.11
# LONG register version (32-bit signed integers, little-endian)
#---------------------------------------------------------------------------#
import os, sys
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
# LONG to registers converter (little-endian)
#---------------------------------------------------------------------------#
def long_to_registers_le(value):
    """Convert Python int → 2 Modbus 16-bit registers (little-endian: low word first)."""
    try:
        value = int(value)
    except:
        value = 999
    low = value & 0xFFFF
    high = (value >> 16) & 0xFFFF
    return [low, high]

#---------------------------------------------------------------------------#
# Initialize Modbus datastore
# Each LONG = 2 registers
#---------------------------------------------------------------------------#
total_longs = 150#nSensor * number_of_channels_per_sensor
total_registers = total_longs * 2

store = ModbusDeviceContext(
    di=ModbusSequentialDataBlock(0, [111] * total_registers),
    co=ModbusSequentialDataBlock(0, [333] * total_registers),
    hr=ModbusSequentialDataBlock(0, [0]   * total_registers),
    ir=ModbusSequentialDataBlock(0, [444] * total_registers)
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
            all_registers = []

            for iSensor in range(nSensor):
                csv_file = CSVdataLIST[iSensor]

                try:
                    with open(csv_file, "r") as f:
                        last_line = f.readlines()[-1]
                        columns = last_line.strip().split(",")

                    for iVar in range(number_of_channels_per_sensor):
                        try:
                            val = int(float(columns[iVar]))  # Convert CSV value to int
                        except:
                            val = 999

                        regs = long_to_registers_le(val)
                        all_registers.extend(regs)

                except FileNotFoundError:
                    logger.info(f"File not found: {csv_file}. Skipping update.")
                except Exception as e:
                    logger.info(f"Error parsing {csv_file}: {e}")

            # Write LONG registers to Input Registers (function code 4)
            context[0].setValues(4, 0, all_registers)
            logger.info(f"Updated LONG Modbus registers (LE): {all_registers}")

        except Exception as e:
            logger.error(f"Error in updating_writer: {e}")

        await asyncio.sleep(delaytime)

#---------------------------------------------------------------------------#
# Async main server runner
#---------------------------------------------------------------------------#
async def run_server():
    asyncio.create_task(updating_writer(context, nSensor, SensorDataDir, delaytime))
    logger.info("Starting LONG Modbus server (little-endian)...")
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
