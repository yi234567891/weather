float temperature = 29.6;
float humidity = 83.0;
float windSpeed = 7.2;
float rainfall = 12.0;
float pressure = 1006.0;
float visibility = 4800.0;
float aqi = 58.0;
float lightningRisk = 45.0;
float cloudCover = 76.0;

void setup() {
  Serial.begin(9600);
}

void loop() {
  Serial.print("{\"device_id\":\"station-001\",\"city\":\"campus-station\",\"temperature\":");
  Serial.print(temperature, 1);
  Serial.print(",\"humidity\":");
  Serial.print(humidity, 1);
  Serial.print(",\"wind_speed\":");
  Serial.print(windSpeed, 1);
  Serial.print(",\"rainfall\":");
  Serial.print(rainfall, 1);
  Serial.print(",\"pressure\":");
  Serial.print(pressure, 1);
  Serial.print(",\"visibility\":");
  Serial.print(visibility, 0);
  Serial.print(",\"aqi\":");
  Serial.print(aqi, 0);
  Serial.print(",\"lightning_risk\":");
  Serial.print(lightningRisk, 0);
  Serial.print(",\"cloud_cover\":");
  Serial.print(cloudCover, 0);
  Serial.println("}");

  temperature += 0.1;
  if (temperature > 34.0) {
    temperature = 29.6;
  }

  delay(3000);
}
