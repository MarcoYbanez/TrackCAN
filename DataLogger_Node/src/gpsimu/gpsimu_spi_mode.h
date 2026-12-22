/* SPI mode 3 (CPOL = 1, CPHA = 1) for every device on the shared LPSPI3 bus: the ISM330DHCX specifies its SPI timing "in mode 3" (DS13012 Table 5, p.14, and
 * Figures 8-12, p.21-23), the MCP3204/3208 ADC supports modes 0,0 and 1,1 (DS21298E p.1), so one mode serves both and SCK idles at the same level between
 * transfers to different devices (TCAN-44, section 4.3). This is the only place the mode is chosen: OR it into the operation of every spi_dt_spec on the bus. */
#ifndef GPSIMU_SPI_MODE_H
#define GPSIMU_SPI_MODE_H

#define GPSIMU_SPI_MODE3 (SPI_MODE_CPOL | SPI_MODE_CPHA)

#endif
