
#include "bootloader_control.h"
#include "gpsimu_spi_mode.h"
#ifdef DATALOGGER_GPSIMU
#include "gpsimu.h"
#endif
#ifndef DATALOGGER_NO_SD
#include "transfer/usb_transfer.h"
#endif
#include <stdio.h>
#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/entropy.h>
#include <zephyr/drivers/spi.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/gpio/gpio_utils.h>

#ifndef DATALOGGER_NO_SD
#include "logger/sd_logger.h"
#endif

/* GPIO */
// #define IN_PIN DT_ALIAS(in)
const struct gpio_dt_spec gp_pin = GPIO_DT_SPEC_GET(DT_PATH(user, out_pin), gpios);
const struct gpio_dt_spec in_pin = GPIO_DT_SPEC_GET(DT_PATH(user, in_pin), gpios);

/* RANDOM GENERATOR */
#define RAND_GEN DT_ALIAS(rand_gen)
const struct device *random_gen = DEVICE_DT_GET(RAND_GEN);

/* ENGINE MANAGEMENT ADC*/
#define ENG_SPI DT_ALIAS(eng_spi)
const struct spi_dt_spec eng_spi = SPI_DT_SPEC_GET(ENG_SPI, SPI_WORD_SET(8) | SPI_OP_MODE_MASTER | SPI_TRANSFER_MSB | GPSIMU_SPI_MODE3, 0);
// const struct spi_dt_spec *engine_management_adc = SPI_DT_SPEC_GET(ENG_SPI);
//  const struct device *random_gen = DEVICE_DT_GET(DT_CHOSEN(zephyr_entropy));

int main(void)
{
	if (bootloader_control_start() < 0) {
		printf("USB bootloader request unavailable\n");
	}
#ifndef DATALOGGER_NO_SD
	sd_logger_start(); /* the SD card logger runs in its own thread */
	if (usb_transfer_start() < 0)
	{
		printf("USB log copy unavailable\n");
	}
#endif
#ifdef DATALOGGER_GPSIMU
	if (gpsimu_start() < 0)
	{
		printf("GPS/IMU layer unavailable\n");
	}
#endif

	struct spi_buf_set rx_channels[8] = {
		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },
		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },
		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000000, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },
	};

	struct spi_buf_set tx_channels[8] = {
		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000110, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },
		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000110, 0b01000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000110, 0b10000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000110, 0b11000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000111, 0b00000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },
		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000111, 0b01000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000111, 0b10000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },

		{ .buffers =
			  (struct spi_buf[]){
				  { .buf = (void *)(char[]){ 0b00000111, 0b11000000, 0b00000000 }, .len = 3 },
			  },
		  .count = 1 },
	};

	if (!gpio_is_ready_dt(&gp_pin))
	{
		printf("GPIO GP BAD");
	}
	else
	{
		printf("GPIO ENG GP GOOOD\n");
	}

	if (!gpio_is_ready_dt(&in_pin))
	{
		printf("GPIO IN BAD");
	}
	else
	{
		printf("GPIO ENG GP GOOOD\n");
	}

	if (!spi_is_ready_dt(&eng_spi))
	{
		printf("GPIO ENG SPI BAD");
	}
	else
	{
		printf("GPIO ENG SPI GOOOD\n");
	}

	printf("GPIO READY\n");

	gpio_pin_configure_dt(&gp_pin, GPIO_OUTPUT_ACTIVE);
	gpio_pin_configure_dt(&gp_pin, GPIO_INPUT);

	while (1)
	{
		uint32_t x = 100;
		int ret = entropy_get_entropy(random_gen, (uint8_t *)&x, sizeof(x));
		// int ret = entropy_get_entropy(random_gen, (uint8_t *)&x, sizeof(x));

		printf("true random number: %u\n", (uint32_t)x);
		printf("PIN READ: %u\n", (uint32_t)gpio_pin_get_raw(in_pin.port, in_pin.pin));
		printf("PIN OUT: %u\n", (uint32_t)gpio_pin_get_dt(&gp_pin));

		for (int i = 0; i < 3; ++i)
		{
			spi_transceive_dt(&eng_spi, &tx_channels[i], &rx_channels[i]);
			char *res = (char *)rx_channels[i].buffers[0].buf;

			uint32_t channel_value = 0;
			channel_value |= ((res[1] & 0x0F) << 8) | res[2];
			printf("SPI_READ -- CH %d: %d\n", i, channel_value);
		}

		k_msleep(900);
	}

	return 0;
}
