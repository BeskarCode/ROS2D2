// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Live and Setup are for a PC or a tablet. A phone (a finger, and a short side under 500 px) goes to its own
// view: a basic Live and the virtual controller. First in the page's head, so nothing else loads before.
if (matchMedia('(pointer: coarse)').matches && Math.min(screen.width, screen.height) < 500) location.replace('phone.html');
