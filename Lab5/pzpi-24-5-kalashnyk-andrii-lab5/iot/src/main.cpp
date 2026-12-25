// Вимірювальний вузол AquaStar: лише вимірює й попереджає, обладнанням не керує.
#include <Arduino.h>

#include "Node.h"

static Node node;

void setup() { node.begin(); }

void loop() {
    node.update();
    delay(5);
}
