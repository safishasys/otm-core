"use strict";

var $ = require('jquery'),
    config = require('treemap/lib/config.js'),
    _ = require('lodash'),
    Bacon = require('baconjs'),
    reverse = require('reverse');

module.exports = function () {
    function geocodeServer(address, magicKey, forStorage) {
        if (forStorage) {
            return Bacon.once(new Bacon.Error("Enter the planting address manually."));
        }
        return Bacon.fromPromise($.getJSON(reverse.geocode(), {
            address: address, key: magicKey
        }));
    }

    var isValidLatLng = function(response) {
        var lat = parseFloat(response && response.lat),
            lng = parseFloat(response && response.lng),
            point;

        if (!(!_.isNaN(lat) && !_.isNaN(lng) &&
            lat >= -90 && lat <= 90 &&
            lng >= -180 && lng <= 180)) {
            return false;
        }

        point = latLngToWebMercator(lat, lng);
        return pointIsInExtent(point.x, point.y);
    };

    var latLngToWebMercator = function(lat, lng) {
        var earthRadius = 6378137,
            x = lng * Math.PI / 180 * earthRadius,
            y = Math.log(Math.tan((90 + lat) * Math.PI / 360)) * earthRadius;

        return {
            x: x,
            y: y
        };
    };

    var pointIsInExtent = function(x, y) {
        var extent = config.instance && config.instance.extent;

        if (!extent) {
            return true;
        }

        return x >= extent.xmin &&
            x <= extent.xmax &&
            y >= extent.ymin &&
            y <= extent.ymax;
    };

    return {
        geocodeStream: function(datumStream, forStorage) {
            return datumStream.flatMap(function (datum) {
                return geocodeServer(datum.text, datum.magicKey, forStorage);
            }).flatMap(function(response) {
                if (isValidLatLng(response)) {
                    return Bacon.once(response);
                } else {
                    return Bacon.once(
                        new Bacon.Error(config.geocoder.errorString));
                }
            });
        },

        // Temporary search results cannot populate saved address fields.
        reverseGeocodeStream: function() { return Bacon.never(); }
    };
};
