"""
@Author:        Nathan Martin
@Date:          11/12/2026
@Name:          route_io.py
@Description:   This file contains data imported into data classes
"""
from . import *

with open("source/delivery/route_io/data_files/Day-1.csv", "r") as day_1:
    day_1_csv = csv.reader(day_1) # reads the data in the csv file
    day_1_data = list(day_1_csv) # converts the csv data into a list of lists (a 2D array)


day_1_shifts = {} # empty dictionary
current_area = ""


# loop through day_1_data
for row in day_1_data[1:]: # skips the first row (headers)
    # variables for the different segments of the data
    area = row[0]
    shift = row[1]
    sector = row[2]
    # section for filling in areas
    if area != "":
        current_area = area
    else:
        area = current_area

    # section for shifts
    if shift not in day_1_shifts:
        day_1_shifts[shift] = {} # creates a new dictionary for the shift if it doesn't exist 

    if area not in day_1_shifts[shift]:
        day_1_shifts[shift][area] = []

    if sector not in day_1_shifts[shift][area]:
        day_1_shifts[shift][area].append(sector) # adds the sector to the list of sectors for the area in the shift


print(day_1_shifts)
