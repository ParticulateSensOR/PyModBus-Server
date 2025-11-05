# this script runs a modbus server on the raspberry pi
# please see:
# https://pymodbus.readthedocs.io/en/v1.3.2/examples/updating-server.html

# need to install pymodbus, twisted, and service_identity modules    
#---------------------------------------------------------------------------# 
#(1) import remaining libraries/modules that we need
#    libraries include datetime, time, pymodbus, twisted, and service_identity
#    insallation using python3.5 -m pip install XXXX from terminal window
#(2) Use PyModbus 3.11 Created by CRS 11-5-25 for the Pierra SensORS
#---------------------------------------------------------------------------#
import os, sys
import datetime, time

import logging


from pymodbus.server import StartTcpServer
from pymodbus.pdu.device import ModbusDeviceIdentification
from pymodbus.datastore import ModbusSequentialDataBlock
from pymodbus.datastore import ModbusDeviceContext, ModbusServerContext
from pymodbus.framer import FramerRTU, FramerAscii

# 
from twisted.internet.task import LoopingCall

#---------------------------------------------------------------------------#
#(2) Setup: get inputs from shell & define output directories
#---------------------------------------------------------------------------#
DataOutDirectory = "/media/particulatepi/data/PMoutputData/" #output directory
sensorType = "PMS5003st"
delaytime = 5 # seconds 
RPiIP = '192.168.13.121' # IP address for Raspberry Pi & match modem
number_of_channels_per_sensor = 18 # this is the number of variables that we are sending per sensor

##### Uncomment for Troubleshooting
nSensor = 3
SensorDataDir  = [0] * nSensor
##
ModbusPort = int(5020)
##
site = "BOX"
##
sn1 = "1"
sn2 = "2"
sn3 = "3"
##
SensorDataDir[0] = (DataOutDirectory + sensorType + "_sn" +sn1 + "_" + "1Min.txt")
SensorDataDir[1] = (DataOutDirectory + sensorType + "_sn" +sn2 + "_" + "1Min.txt")
SensorDataDir[2] = (DataOutDirectory + sensorType + "_sn" +sn3 + "_" + "1Min.txt")
#print (str(SensorDataDir[0]))

######################################### 
#(2) create log
######################################### 
ServerfleLog = (DataOutDirectory + "_Server_" + "Log.txt")

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

formatter = logging.Formatter('%(asctime)s:%(filename)s:%(funcName)s:%(levelname)s:%(levelno)s:%(message)s')

file_handler = logging.FileHandler(ServerfleLog)
file_handler.setFormatter(formatter)

logger.addHandler(file_handler)

#---------------------------------------------------------------------------# 
#(3) Functions
#---------------------------------------------------------------------------#
def updating_writer(a):
    ''' A worker process that runs every so often and
    updates live values of the context. It should be noted
    that there is a race condition for the update.

    :param arguments: The input arguments to the call
    '''

    #---------------------------------
    # To server:
    #--------------------------------- 
    context  = a[0] #modbus context
    
    # value = 999 unless read data 
    nSensor = a[1]
    values = [int(999)] * (number_of_channels_per_sensor * nSensor)
    #print(values)
    # this should be where the 1-min data is stored
    CSVdataLIST = a[2]
    #print (str(CSVdataLIST))
    
    for iSensor in range(nSensor):
        
        # adjust the starting point in Modbus device eg. iSensor 0 = 0; iSensor 1 = 24
        offset = iSensor * number_of_channels_per_sensor 
        
        iCSVfile = CSVdataLIST[iSensor] #1-min data 
        #print (str(iCSVfile))
        try:
            with open(iCSVfile, "r") as myfile:
                PtowerDATA = myfile.readlines()[-1] #-1 = last line 
        except:
            logger.info('Did not update server')
        
        #print(PtowerDATA) # uncomment for trouble shooting
        
        try:
            for iVar in range(number_of_channels_per_sensor):
                values[iVar + offset] = int(PtowerDATA.split(',')[iVar])
        except:
            logger.info('Error parsing plantower data to MODBUS format')
         
        print(values) # uncomment for troubleshooting
  
    # Put bundled data into the modbus context using input registers starting at address 0
    register = 4 #input register
    device = 0
    address  = 0 #start at 0
    #values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18]
    context[device].setValues(4, 0, values)
    #print(str(context[device].setValues(4, 0, values))) #Uncomment to trouble shoot. A good Value is "None"

    
    

#---------------------------------------------------------------------------#
#initializations
#---------------------------------------------------------------------------#
# data store
nSpace = (60)# (nSensor * number_of_channels_per_sensor)


try:
        store = ModbusDeviceContext(
        di = ModbusSequentialDataBlock(0, [111]*nSpace),
        co = ModbusSequentialDataBlock(0, [333]*nSpace),
        hr = ModbusSequentialDataBlock(0, [0]*nSpace),
        ir = ModbusSequentialDataBlock(0, [444]*nSpace))
        context = ModbusServerContext(devices=store, single=True)
        
except:
    logger.info('Failed initializing server')
    


# server information
try:
    identity = ModbusDeviceIdentification()
    identity.VendorName  = 'pymodbus'
    identity.ProductCode = 'PM'
    identity.VendorUrl   = 'http://github.com/bashwork/pymodbus/'
    identity.ProductName = 'pymodbus Server'
    identity.ModelName   = 'pymodbus Server'
    identity.MajorMinorRevision = '1.0'
except:
    pass

#---------------------------------------------------------------------------#
# run the server you want
#---------------------------------------------------------------------------#
logger.info('Starting Modbus Server')

#This updates the server
loop = LoopingCall(f=updating_writer, a=(context, nSensor, SensorDataDir, ServerfleLog))
loop.start(delaytime) 

#try to start the modbus server 
nTry = 0 # counter for modbus server fails

while (nTry < 24):
    try:
        StartTcpServer(context, identity=identity, address=(RPiIP, ModbusPort))
    except:
        logger.info('Error: Restarting Modbus Server')
        time.sleep(0.1) # wait 15 minutes - based on validation criteria for hour
        
        nTry += 1
        
        if (nTry == 23):
            logger.info('No Longer Trying to Start the Server')
            sys.exit(1)

        

