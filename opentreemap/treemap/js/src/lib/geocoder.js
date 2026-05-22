"use strict";

var $ = require('jquery'),
    config = require('treemap/lib/config.js'),
    _ = require('lodash'),
    Bacon = require('baconjs'),
    reverse = require('reverse');

// ``coordToLatLng`` converts a 2d coordinate array or an object
// to an object with ``lat`` and ``lng`` values.
function coordToLatLngObject(latLng) {
    var lat, lng;
    if (_.isArray(latLng)) {
        lat = latLng[0];
        lng = latLng[1];
    } else {
        if (latLng.lat) { lat = latLng.lat; }
        if (latLng.lng) { lng = latLng.lng; }
        if (latLng.lon) { lng = latLng.lon; }
        if (latLng.x) { lng = latLng.x; }
        if (latLng.y) { lat = latLng.y; }
    }
    return {
        lat: lat,
        lng: lng
    };
}

// ``latLngToParam`` converts an object with ``lat`` and ``lng``
// values to a string suitable to be passed as a ``location`` query
// string argument to the ESRI reverse geocoder REST service
function latLngToParam(latLng) {
    return latLng.lng + ', ' + latLng.lat;
}

exports = module.exports = function () {
    var geocodeServer = function (address, magicKey, forStorage) {
        var data = {
            address: address,
            key: magicKey
        };
        if (forStorage) {
            data.forStorage = true;
        }
        if (config.instance && config.instance.extent) {
            _.extend(data, config.instance.extent);
        }
        var deferred = $.Deferred();

        $.ajax({
            url: reverse.geocode(),
            type: 'GET',
            data: data,
            dataType: 'json'
        }).then(function(response) {
            if (isValidLatLng(response)) {
                deferred.resolve(response);
            } else {
                directEsriGeocodeClient(address, magicKey)
                    .then(deferred.resolve, deferred.reject);
            }
        }, function () {
            directEsriGeocodeClient(address, magicKey)
                .then(deferred.resolve, deferred.reject);
        });

        return Bacon.fromPromise(deferred.promise());
    };

    var directEsriGeocodeClient = function(address, magicKey) {
        var data = {
            SingleLine: address,
            magicKey: magicKey,
            outSR: 3857,
            maxLocations: 5,
            f: 'json'
        };

        if (config.instance && config.instance.extent) {
            data.searchExtent = JSON.stringify(_.extend({
                spatialReference: {wkid: 102100}
            }, config.instance.extent));
        }

        return $.ajax({
            url: '//geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates',
            type: 'GET',
            data: data,
            crossDomain: true,
            dataType: 'jsonp'
        }).then(function(response) {
            var candidate = _.find(response.candidates || [], candidateIsInExtent),
                location = candidate && candidate.location;

            if (location && location.x && location.y) {
                return webMercatorToLatLng(location.x, location.y);
            } else {
                return $.Deferred().reject(response).promise();
            }
        });
    };

    var candidateIsInExtent = function(candidate) {
        var extent = config.instance && config.instance.extent,
            location = candidate && candidate.location;

        if (!extent || !location) {
            return !!location;
        }

        return pointIsInExtent(location.x, location.y);
    };

    var webMercatorToLatLng = function(x, y) {
        var earthRadius = 6378137,
            lng = x / earthRadius * 180 / Math.PI,
            lat = (2 * Math.atan(Math.exp(y / earthRadius)) -
                   Math.PI / 2) * 180 / Math.PI;

        return {
            lat: lat,
            lng: lng
        };
    };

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

    var token = null;
    var reverseGeocodeClient = function(latLng, distance) {
        var url = '//geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/reverseGeocode';
        var params = {
            'location': latLngToParam(latLng),
            'distance': distance,
            'outSR': '3857', // Returning web mercator given latlng is a helpful side-effect
            'f': 'json',
            'forStorage': 'true',
        };
        var opts = {
            url: url,
            type: 'GET',
            data: params,
            crossDomain: true,
            dataType: 'jsonp'
        };

        if (token !== null) {
            opts.data.token = token;
            return Bacon.fromPromise($.ajax(opts));
        } else {
            return Bacon.fromPromise(
                $.getJSON(reverse.get_geocode_token())
                    .then(function(response) {
                        token = response.token;
                        opts.data.token = token;

                        return $.ajax(opts);
                    })
                    .fail(function() {
                        token = null;
                    })
            );
        }

        return Bacon.fromPromise(
            $.ajax());
    };


    return {
        geocodeStream: function(datumStream, forStorage) {
            return datumStream.flatMap(function (datum) {
                return geocodeServer(datum.text, datum.magicKey, forStorage);
            }).flatMap(function(response) {
                if (response.lat && response.lng) {
                    return Bacon.once(response);
                } else {
                    return Bacon.once(
                        new Bacon.Error(config.geocoder.errorString));
                }
            });
        },

        reverseGeocodeStream: function(coordStream) {
            return coordStream.map(coordToLatLngObject).flatMap(function (latLng) {
                return reverseGeocodeClient(latLng, config.reverseGeocodeDistance || 200);
            }).flatMap(function (response) {
                if (response && response.address) {
                    return Bacon.once(response);
                } else {
                    return Bacon.once(new Bacon.Error(
                        config.geocoder.reverseGeocoderErrorString));
                }
            });
        }
    };
};
